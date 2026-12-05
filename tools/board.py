#!/usr/bin/env python3
"""The product board: one list of everything in flight, read from the repository itself, so nothing drops out of view.

Prints, in this order:
  1. Launch: the launch check's blockers (kgkit/launch_check.py on a checkout of main).
  2. Stale roadmap rows: rows that name a merged pull request but are not marked done (the roadmap must be fixed).
  3. In flight: roadmap rows marked next, in review, partly or decision, and every not-done row of the launch milestone.
  4. Waiting on the owner: rows of the STATUS.md open-loops table whose "Waiting on" names the owner.
  5. Open pull requests, with whether Ship it is ticked and whether any check failed.
  6. Red flags: failed checks on open pull requests, a launcher version on main that was not released, a failed
     latest run of any workflow on main. Exit 1 when there is any: they are fixed in the same turn.

Usage (from a checkout of the status branch): python3 tools/board.py --main <path to a checkout of main>
Needs the GitHub CLI (gh) signed in. Every working reply about the project ends with this output.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SHOW = ("next", "in review", "partly", "decision", "in progress", "built")


def gh(*args: str):
    """A GitHub REST call through gh. Fails loudly: a board built on a failed lookup would hide work."""
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"board: GitHub lookup failed ({' '.join(args[:2])}): {out.stderr.strip()[:200]}")
    return json.loads(out.stdout) if out.stdout.strip() else None


def repo_name() -> str:
    url = subprocess.run(["git", "-C", str(HERE), "remote", "get-url", "origin"], capture_output=True, text=True).stdout
    m = re.search(r"github\.com[/:]([^/]+/[^/.\s]+)", url)
    if not m:
        sys.exit("board: could not read the repository name from git remote origin")
    return m.group(1)


def roadmap_rows(text: str):
    section = ""
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] in ("Feature", "Layer", "What", "Item", "Door"):
            continue
        yield section, cells


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True, help="path to a checkout of the main branch")
    ap.add_argument("--short", action="store_true", help="the reply footer: launch, stale rows, in-flight titles, owner count")
    args = ap.parse_args(argv)
    main_dir = Path(args.main)
    repo = repo_name()

    print("## Board")
    # 1. Launch
    lc = subprocess.run([sys.executable, "-m", "kgkit.launch_check", "--config", "kit.tinnitus.yaml",
                         "--records", "records/tinnitus.records.json"], cwd=main_dir, capture_output=True, text=True)
    blockers = [ln[2:].strip() for ln in lc.stdout.splitlines() if ln.startswith("- ❌")]
    print(f"\nLaunch: {len(blockers)} blocker(s)" + ("" if blockers else ", ready to switch on"))
    for b in blockers:
        print(f"- {b}")

    # 2 and 3. Roadmap
    states: dict[int, str] = {}
    stale, flight = [], []
    for section, cells in roadmap_rows((HERE / "ROADMAP.md").read_text(encoding="utf-8")):
        feature, status = cells[0], cells[1].lower()
        for n in {int(x) for x in re.findall(r"#(\d+)", " ".join(cells))}:
            if n not in states:
                pr = gh("api", f"repos/{repo}/pulls/{n}") or {}
                states[n] = "merged" if pr.get("merged_at") else (pr.get("state") or "unknown")
            if states[n] == "merged" and (status.startswith(("in review", "next")) or "in review" in status):
                stale.append(f"- {feature[:90]}: #{n} merged, roadmap says \"{cells[1]}\"")
        if status.startswith("done"):
            continue
        if section.startswith("M2") or status.startswith(SHOW):
            flight.append(f"- [{section.split(' ')[0]}] {feature[:100]}: {cells[1]}")
    if stale:
        print(f"\nStale roadmap rows ({len(stale)}): fix ROADMAP.md")
        print("\n".join(stale))
    if args.short:
        print(f"\nIn flight ({len(flight)}): " + "; ".join(f.split("] ", 1)[1].split(":")[0][:40] for f in flight))
    else:
        print(f"\nIn flight ({len(flight)})")
        print("\n".join(flight) or "- none")

    # 4. Owner
    status_md = (HERE / "STATUS.md").read_text(encoding="utf-8")
    owner = []
    for line in status_md.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 3 and "owner" in cells[1].lower() and cells[0] not in ("Item", "---"):
            owner.append(f"- {cells[0]} (since {cells[2]})")
    print(f"\nWaiting on the owner ({len(owner)})")
    print("\n".join(owner[:6] if args.short else owner) or "- nothing")
    if args.short and len(owner) > 6:
        print(f"- and {len(owner) - 6} more (STATUS.md, Open loops)")

    # 5. Pull requests
    prs = gh("api", f"repos/{repo}/pulls?state=open&per_page=50") or []
    print(f"\nOpen pull requests ({len(prs)})")
    red = []
    for p in prs:
        ticked = "ticked" if re.search(r"- \[[xX]\] \*\*Ship it\*\*", p.get("body") or "") else "not ticked"
        runs = (gh("api", f"repos/{repo}/commits/{p['head']['sha']}/check-runs?per_page=100") or {}).get("check_runs", [])
        bad = sorted({r["name"] for r in runs if r.get("conclusion") in ("failure", "timed_out", "cancelled")})
        if bad:
            red.append(f"- #{p['number']}: {', '.join(bad)} failed: find the cause and fix it this turn")
        print(f"- #{p['number']} {p['title']} ({p['user']['login']}, {ticked}{', CHECKS FAILED' if bad else ''})")

    # 6. Red flags (friction 2 Dec: a failing check and a missing release went unfixed for a day). Every one of these
    # is Claude's to fix in the same turn, before anything else; never hand it to the owner as "merge with bypass".
    m = re.search(r'^VERSION = "([^"]+)"', (main_dir / "launcher" / "server.py").read_text(encoding="utf-8"), re.M)
    rel = gh("api", f"repos/{repo}/releases/latest") or {}
    latest = (rel.get("tag_name") or "").removeprefix("launcher-v")
    if m and latest and m.group(1) != latest:
        red.append(f"- Launcher {m.group(1)} is on main but the latest release is {latest}: find out why it did not publish and fix it")
    mainruns = (gh("api", f"repos/{repo}/actions/runs?branch=main&per_page=20") or {}).get("workflow_runs", [])
    newest = {}
    for r in mainruns:
        newest.setdefault(r["name"], r)
    for name, r in newest.items():
        if r.get("conclusion") == "failure":
            red.append(f"- main: latest '{name}' run failed ({r['html_url']}): fix it")
    # Drafting computer (friction 2 Dec: the Studio drafted nothing and nobody noticed). Once the owner has set up the
    # nightly job on a computer, write the date into EXPECT_LOCAL_DRAFTING on this branch; from then on, no drafts
    # arriving for 26 hours is a red flag.
    marker = Path(__file__).resolve().parents[1] / "EXPECT_LOCAL_DRAFTING"
    if marker.exists():
        runs = (gh("api", f"repos/{repo}/actions/workflows/drafting.yml/runs?event=push&per_page=1") or {}).get("workflow_runs", [])
        last = runs[0]["created_at"] if runs else ""
        import datetime as _dt
        age = (_dt.datetime.now(_dt.timezone.utc) - _dt.datetime.fromisoformat(last.replace("Z", "+00:00"))).total_seconds() / 3600 if last else 1e9
        if age > 26:
            red.append(f"- No drafts from the drafting computer for {'ever' if not last else f'{age:.0f} hours'}: check the launcher's last run on that computer and fix it")
    # GitHub automation stopped (seen 2 Dec after an Actions policy change): no workflow run at all for 3 hours while
    # pull requests are open.
    allruns = (gh("api", f"repos/{repo}/actions/runs?per_page=1") or {}).get("workflow_runs", [])
    if allruns and prs:
        import datetime as _dt
        lastrun = _dt.datetime.fromisoformat(allruns[0]["created_at"].replace("Z", "+00:00"))
        if (_dt.datetime.now(_dt.timezone.utc) - lastrun).total_seconds() > 3 * 3600:
            red.append(f"- No GitHub automation has run since {allruns[0]['created_at']}: checks on open pull requests cannot pass")
    # Reviews waiting (friction 5 Dec: new nightly items queued behind a review for 10 days and nobody said so). The
    # nightly opens a new review only when none is open, so an old open review holds everything back.
    import datetime as _dt
    for p in prs:
        if (p.get("title") or "").startswith("Nightly proposals"):
            age = (_dt.datetime.now(_dt.timezone.utc) - _dt.datetime.fromisoformat(p["created_at"].replace("Z", "+00:00"))).days
            if age >= 7:
                red.append(f"- Review #{p['number']} open for {age} days: new nightly items wait behind it. Tell the owner (Approve drafts screen) in one line")
    print(f"\nRed flags ({len(red)})")
    print("\n".join(red) or "- none")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
