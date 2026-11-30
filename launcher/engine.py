"""Launcher engine: stand up a new section of the hub (step 1 Topic, step 5 First build, and the control page).

Every action is a plain function: all input arrives with the call, nothing is asked mid-run, and errors are plain
English with what to do next (LauncherError). The engine has no Mac-only parts and talks to GitHub through its web
API only (no git, no gh), so the same code can run behind a hosted page later.

  propose(topic, ...)        ask a language model (any OpenAI-compatible server) for the section's settings and
                             starter records, as a proposal the owner reviews and edits
  check(proposal, http)      look every standard code up in the Ontology Lookup Service (EBI) and grade it
                             exact, close or not found; check the urgent-care source
  section_files(...)         the files the section needs: settings, evidence fields, starter records, hub entry
  open_pull_request(...)     one pull request with those files; the owner ticks Ship it to switch the section on
  status(...)                the control page: each section, its records, open reviews and last nightly run
"""
from __future__ import annotations

import base64
import copy
import datetime as dt
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

import yaml

ROOT = Path(__file__).resolve().parents[1]
OLS = "https://www.ebi.ac.uk/ols4/api"
ONTOLOGY_OF = {"MONDO": "mondo", "HP": "hp", "UBERON": "uberon", "MAXO": "maxo", "CHEBI": "chebi", "DOID": "doid"}
# Public-health sources accepted for the urgent-care wording (the owner confirms the text on the page itself).
HEALTH_SOURCES = ("nhs.uk", "cdc.gov", "nih.gov", "medlineplus.gov", "who.int", "nice.org.uk", "mayoclinic.org",
                  "healthdirect.gov.au", "gesundheitsinformation.de")
CODE = re.compile(r"^[A-Z][A-Z0-9]*:\d+$")
SECTION_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
KINDS_FOR_CODES = {"condition": ["MONDO", "HP"], "related_condition": ["MONDO", "HP"], "anatomy": ["UBERON"]}


class LauncherError(Exception):
    """A problem the person can fix; the message says how."""


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40]


# ---- step 1: the proposal -----------------------------------------------------------------------------------

PROMPT = """You help set up a new section of an open, cited knowledge base about a health topic.
Topic: {topic}
{hint}
Answer with ONE JSON object and nothing else, with these keys:
  "title": the section's site title (2-4 words, ending in "Atlas"),
  "tagline": one plain sentence saying what the section maps,
  "subject": a short noun phrase for the topic (lower case),
  "central": {{"name": ..., "kind": "condition" | "anatomy" | "related_condition", "code": a standard code such as
             MONDO:0005015, HP:0012743 or UBERON:0035818, or "" if you are not sure}},
  "related": a list of up to 6 {{"name", "kind", "code", "relation"}} for closely related conditions or body parts;
             relation is one of "related_to", "has_phenotype", "located_in", "subtype_of",
  "trials_query": the term to search ClinicalTrials.gov with,
  "paper_terms": 1-5 phrases a paper title would contain,
  "urgent_care": {{"text": when to seek urgent care, in plain words, or "" if not a medical condition,
                  "source_url": the public-health page (for example nhs.uk) that says so, or ""}}
Use only codes you are sure of; an empty code is better than a wrong one. Never invent a source address."""


def ask_model(prompt: str, base_url: str, model: str, api_key: str = "",
              post: Callable[[str, dict, dict], dict] | None = None) -> dict:
    """One chat request to an OpenAI-compatible server (a local model server or a hosted one); returns the JSON
    object the model answered with."""
    if not base_url or not model:
        raise LauncherError("No model is set: enter the model server address and the model name under Connect.")
    body = {"model": model, "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {api_key}"} if api_key else {})}
    url = base_url.rstrip("/") + "/chat/completions"
    try:
        data = (post or _post_json)(url, body, headers)
        text = data["choices"][0]["message"]["content"]
    except LauncherError:
        raise
    except Exception as exc:  # noqa: BLE001 - any failure becomes a plain message
        raise LauncherError(f"The model server did not answer ({exc}). Check that it is running and the address "
                            "and model name under Connect are right.") from exc
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise LauncherError("The model did not answer with a proposal. Try again, or try a larger model.")
    try:
        return json.loads(m.group(0))
    except ValueError as exc:
        raise LauncherError("The model's answer was not valid JSON. Try again, or try a larger model.") from exc


def propose(topic: str, model_call: Callable[[str], dict], code_hint: str = "", section_id: str = "") -> dict:
    """Step 1: the proposal for a new section, cleaned up and with every field present, ready for review."""
    topic = (topic or "").strip()
    if len(topic) < 3:
        raise LauncherError("Type the topic, for example: visceral fat, long COVID, endometriosis.")
    hint = f"The owner says its standard code is {code_hint}." if code_hint else ""
    raw = model_call(PROMPT.format(topic=topic, hint=hint))
    return clean_proposal(raw, topic, code_hint, section_id)


def _code(v) -> str:
    v = str(v or "").strip().upper().replace("_", ":")
    return v if CODE.match(v) else ""


def clean_proposal(raw: dict, topic: str, code_hint: str = "", section_id: str = "") -> dict:
    raw = raw if isinstance(raw, dict) else {}
    central = raw.get("central") if isinstance(raw.get("central"), dict) else {}
    sid = slug(section_id or topic)
    if not SECTION_ID.match(sid):
        raise LauncherError("The section address must be 2-40 lower-case letters, digits or dashes.")
    kinds = {"condition", "anatomy", "related_condition"}
    related = []
    for r in (raw.get("related") or [])[:6]:
        if isinstance(r, dict) and str(r.get("name") or "").strip():
            related.append({"name": str(r["name"]).strip()[:80],
                            "kind": r.get("kind") if r.get("kind") in kinds else "related_condition",
                            "code": _code(r.get("code")),
                            "relation": r.get("relation") if r.get("relation") in
                            ("related_to", "has_phenotype", "located_in", "subtype_of") else "related_to"})
    urgent = raw.get("urgent_care") if isinstance(raw.get("urgent_care"), dict) else {}
    terms = [str(t).strip() for t in (raw.get("paper_terms") or []) if str(t).strip()][:5] or [topic]
    return {
        "id": sid,
        "prefix": "".join(w[0] for w in sid.split("-") if w)[:4] or sid[:3],
        "title": str(raw.get("title") or f"{topic.title()} Atlas").strip()[:60],
        "tagline": str(raw.get("tagline") or f"An open, cited map of what is known about {topic}.").strip()[:200],
        "subject": str(raw.get("subject") or topic).strip().lower()[:80],
        "central": {"name": str(central.get("name") or topic).strip()[:80],
                    "kind": central.get("kind") if central.get("kind") in kinds else "condition",
                    "code": _code(code_hint) or _code(central.get("code"))},
        "related": related,
        "trials_query": str(raw.get("trials_query") or topic).strip()[:80],
        "paper_terms": terms,
        "urgent_care": {"text": str(urgent.get("text") or "").strip()[:600],
                        "source_url": str(urgent.get("source_url") or "").strip()[:300]},
    }


# ---- step 1 continued: checks ---------------------------------------------------------------------------------

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def lookup(code: str, get_json: Callable[[str], dict]) -> dict | None:
    """The term behind a code in the Ontology Lookup Service: label, synonyms, definition and its page. None when
    the code is not found."""
    prefix = code.split(":", 1)[0]
    onto = ONTOLOGY_OF.get(prefix)
    if not onto:
        return None
    url = f"{OLS}/ontologies/{onto}/terms?obo_id={urllib.parse.quote(code)}"
    try:
        data = get_json(url)
    except Exception:  # noqa: BLE001 - the caller reports "could not check"
        raise
    terms = ((data or {}).get("_embedded") or {}).get("terms") or []
    if not terms:
        return None
    t = terms[0]
    desc = t.get("description") or []
    return {"code": code, "label": t.get("label") or "", "synonyms": t.get("synonyms") or [],
            "definition": (desc[0] if isinstance(desc, list) and desc else str(desc or "")),
            "url": f"https://purl.obolibrary.org/obo/{code.replace(':', '_')}"}


def check(proposal: dict, get_json: Callable[[str], dict]) -> dict:
    """Grade every code: exact (the term's name or a synonym is the record's name), close (the code exists but names
    something else), not found, or not checked. Also checks the urgent-care source. Returns the proposal with a
    `checks` list and `ready` (True when nothing blocks the first build)."""
    p = copy.deepcopy(proposal)
    checks = []
    for item in [p["central"], *p["related"]]:
        code = item.get("code") or ""
        central = item is p["central"]
        if not code:
            checks.append({"item": item["name"], "status": "no code", "blocks": central,
                           "note": "Add the standard code (MONDO, HP or UBERON); look it up at www.ebi.ac.uk/ols4."
                                   + ("" if central else " Without one this record is left out.")})
            continue
        try:
            term = lookup(code, get_json)
        except Exception as exc:  # noqa: BLE001
            checks.append({"item": item["name"], "status": "not checked", "blocks": True,
                           "note": f"The lookup service did not answer ({exc}); try again."})
            continue
        if term is None:
            checks.append({"item": item["name"], "status": "not found", "blocks": central,
                           "note": f"{code} does not exist; correct it" + (" before the first build." if central
                                   else ", or the record is left out.")})
            item["code"] = ""
            continue
        item["term"] = term
        names = {_norm(term["label"]), *(_norm(s) for s in term["synonyms"])}
        exact = _norm(item["name"]) in names
        item["match"] = "exact" if exact else "close"
        checks.append({"item": item["name"], "status": "exact" if exact else "close", "blocks": False,
                       "note": f"{code} is \"{term['label']}\"" + ("" if exact else
                               "; kept as a close match only, not as the record's own code")})
    uc = p["urgent_care"]
    host = (urllib.parse.urlparse(uc.get("source_url") or "").hostname or "").lower()
    if p["central"]["kind"] in ("condition", "related_condition") or uc.get("text"):
        if not uc.get("text"):
            checks.append({"item": "Urgent-care wording", "status": "missing", "blocks": True,
                           "note": "Add when to seek urgent care, from a public-health page, or say it does not apply."})
        elif not any(host == d or host.endswith("." + d) for d in HEALTH_SOURCES):
            checks.append({"item": "Urgent-care wording", "status": "source not accepted", "blocks": True,
                           "note": "Give a public-health page as the source (for example nhs.uk or medlineplus.gov)."})
        else:
            checks.append({"item": "Urgent-care wording", "status": "to confirm", "blocks": False,
                           "note": f"Open {uc['source_url']} and confirm the wording matches it before switching on."})
    p["checks"] = checks
    p["ready"] = not any(c["blocks"] for c in checks)
    return p


# ---- step 5: the files -----------------------------------------------------------------------------------------

def _record(p: dict, item: dict, today: str) -> dict:
    rid = f"{p['prefix']}:{slug(item['name'])}"
    term = item.get("term") or {}
    defn = (term.get("definition") or "").strip()
    rec = {"id": rid, "kind": item["kind"], "name": item["name"][:1].upper() + item["name"][1:],
           "tldr": (defn[:240].rsplit(" ", 1)[0] + "...") if len(defn) > 240 else (defn or f"{item['name']}."),
           "asOf": today, "xrefs": [], "sources": []}
    if item.get("code") and term:
        if item.get("match") == "exact":
            rec["xrefs"] = [item["code"]]
        else:
            rec["closeMatches"] = [{"id": item["code"], "label": term.get("label", "")}]
        rec["sources"].append({"url": term["url"], "label": f"{item['code'].split(':')[0]} ontology term {item['code']}, "
                                                           f"{term.get('label', '')}"})
    return rec


def starter_records(p: dict, today: str) -> list[dict]:
    """The central record plus the related ones, each sourced to its ontology term; related records link to the
    central one. Records without a verified code get no source and are left out (they would be held)."""
    central = _record(p, p["central"], today)
    out = [central] if central["sources"] else []
    for r in p["related"]:
        rec = _record(p, r, today)
        if not rec["sources"] or rec["id"] == central["id"]:
            continue
        if central["sources"]:
            rec["relations"] = [{"predicate": r["relation"], "object": central["id"], "knowledgeLevel": "not_provided",
                                 "agentType": "manual_agent", "publications": [], "quote": ""}]
        out.append(rec)
    return out


def section_settings(p: dict, base: dict, hub_base_url: str = "") -> dict:
    """The section's settings file: the main section's settings with only the topic-specific parts replaced."""
    cfg = copy.deepcopy(base)
    sid, prefix = p["id"], p["prefix"]
    cfg["project"] = {**cfg.get("project", {}), "name": p["title"], "prefix": prefix,
                      "primary_knowledge_source": f"infores:{sid}-kg"}
    cfg.pop("fields", None)
    cfg["fields_file"] = "fields.yaml"
    cfg["extraction"] = {"test_cap": 10, "test_trials": []}
    feeds = cfg.setdefault("feeds", {})
    central_id = f"{prefix}:{slug(p['central']['name'])}"
    if "trials" in feeds:
        feeds["trials"] = {**feeds["trials"], "condition": p["trials_query"], "condition_record": central_id}
    if "papers" in feeds:
        feeds["papers"] = {**feeds["papers"], "query": "(" + " OR ".join(f'TITLE:"{t}"' for t in p["paper_terms"]) + ")"}
    feeds.pop("devices", None)                 # device feeds are topic-specific; add one later in the settings
    codes = cfg.setdefault("codes", {})
    req = dict(codes.get("required") or {})
    for kind in {p["central"]["kind"], *(r["kind"] for r in p["related"])}:
        req.setdefault(kind, KINDS_FOR_CODES.get(kind, []))
    codes["required"] = {k: v for k, v in req.items() if v}
    codes["other_records"] = []
    site = cfg.setdefault("site", {})
    if hub_base_url:
        site["base_url"] = f"{hub_base_url.rstrip('/')}/{sid}"     # the section's address inside the hub
    site.update({"title": p["title"], "tagline": p["tagline"], "subject": p["subject"], "test_site": True,
                 "urgent_care": p["urgent_care"]["text"], "urgent_care_source": p["urgent_care"]["source_url"]})
    return cfg


def hub_text(current: str, sid: str, config: str, records: str) -> str:
    """hub.yaml with the section listed and switched on (comments and other sections kept as they are)."""
    data = yaml.safe_load(current) or {}
    ids = [s.get("id") for s in data.get("sections") or []]
    if sid in ids:
        pattern = re.compile(rf"(-\s*id:\s*{re.escape(sid)}\s*\n(?:\s+(?!-).*\n)*?\s+enabled:\s*)false\b[^\n]*")
        new, n = pattern.subn(r"\1true", current)
        if n == 0 and not re.search(rf"-\s*id:\s*{re.escape(sid)}\s*\n(?:\s+(?!-).*\n)*?\s+enabled:\s*true", current):
            raise LauncherError(f"Could not switch on section {sid} in hub.yaml; set enabled: true there by hand.")
        return new
    entry = f"  - id: {sid}\n    config: {config}\n    records: {records}\n    enabled: true\n"
    return current.rstrip("\n") + "\n" + entry


def local_reader(root: Path) -> Callable[[str], str | None]:
    """Read repository files from a local copy (tests, or a launcher running inside a clone)."""
    def read(path: str) -> str | None:
        f = Path(root) / path
        return f.read_text(encoding="utf-8") if f.is_file() else None
    return read


def section_files(p: dict, read: Callable[[str], str | None] | Path, today: str | None = None) -> dict[str, str]:
    """Every file the first build writes, as {path: text}. Needs a checked proposal (`ready`). `read` returns a
    repository file's text (GitHub.file on the main branch, or local_reader for a local copy)."""
    if not p.get("ready"):
        raise LauncherError("Some checks still block the first build; fix them in step 1 first.")
    if isinstance(read, Path):
        read = local_reader(read)
    today = today or dt.date.today().isoformat()
    sid = p["id"]
    folder = f"topics/{sid}"
    hub_raw = read("hub.yaml")
    if not hub_raw:
        raise LauncherError("The repository has no hub.yaml; this launcher adds sections to a hub.")
    hub = yaml.safe_load(hub_raw)
    main = next(s for s in hub["sections"] if s["id"] == hub.get("legacy_root")) if hub.get("legacy_root") else hub["sections"][0]
    base = yaml.safe_load(read(main["config"]) or "")
    if not isinstance(base, dict):
        raise LauncherError(f"Could not read the main section's settings ({main['config']}).")
    fields_path = str(Path(main["config"]).parent / str(base.get("fields_file") or "")) if base.get("fields_file") else ""
    fields_text = read(fields_path.removeprefix("./")) if fields_path else None
    files = {
        f"{folder}/kit.yaml": f"# Settings for the {p['title']} section, made by the launcher on {today}.\n"
                              "# Copied from the main section's settings; only the topic-specific parts differ.\n"
                              + yaml.safe_dump(section_settings(p, base, hub.get("base_url") or ""), sort_keys=False,
                                               allow_unicode=True, width=110),
        f"{folder}/records.json": json.dumps({"_note": f"Starter records for the {p['title']} section (launcher, {today}): "
                                                       "each sourced to its standard ontology term.",
                                              "records": starter_records(p, today)}, ensure_ascii=False, indent=1) + "\n",
        "hub.yaml": hub_text(hub_raw, sid, f"{folder}/kit.yaml", f"{folder}/records.json"),
    }
    if fields_text:
        files[f"{folder}/fields.yaml"] = fields_text
    return files


# ---- GitHub (web API only) -------------------------------------------------------------------------------------

class GitHub:
    """The few GitHub calls the launcher makes, with a token the owner pasted under Connect. Tests pass `request`."""

    def __init__(self, repo: str, token: str, request: Callable | None = None):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""):
            raise LauncherError("Enter the repository as owner/name, for example my-org/my-atlas.")
        if not token:
            raise LauncherError("No GitHub key: create one under Connect (repository contents and pull requests: "
                                "read and write) and paste it there.")
        self.repo, self.token, self.request = repo, token, request or self._request

    def _request(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request("https://api.github.com" + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "atlas-launcher"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and method == "GET":
                return None
            if exc.code in (401, 403):
                raise LauncherError("GitHub refused the key: it may have expired or lack 'Contents' and 'Pull requests' "
                                    "(read and write) on this repository. Create a new one under Connect.") from exc
            raise LauncherError(f"GitHub answered {exc.code} for {path}.") from exc

    def get(self, path: str):
        return self.request("GET", f"/repos/{self.repo}{path}")

    def file(self, path: str, ref: str = "main") -> str | None:
        data = self.get(f"/contents/{urllib.parse.quote(path)}?ref={urllib.parse.quote(ref)}")
        return base64.b64decode(data["content"]).decode("utf-8") if data and "content" in data else None


def open_pull_request(gh: GitHub, p: dict, files: dict[str, str], today: str | None = None) -> str:
    """Step 5: one branch, one commit per file, one pull request. Returns the pull request's address. Switching the
    section on happens only when the owner ticks Ship it on that pull request."""
    today = today or dt.date.today().isoformat()
    main = gh.get("/git/ref/heads/main")
    if not main:
        raise LauncherError("Could not read the main branch; check the repository name under Connect.")
    branch = f"launcher/{p['id']}-{today}"
    if gh.get(f"/git/ref/heads/{branch}") is None:
        gh.request("POST", f"/repos/{gh.repo}/git/refs", {"ref": f"refs/heads/{branch}", "sha": main["object"]["sha"]})
    for path, text in files.items():
        old = gh.get(f"/contents/{urllib.parse.quote(path)}?ref={urllib.parse.quote(branch)}")
        body = {"message": f"Launcher: {p['title']} section, {path}", "branch": branch,
                "content": base64.b64encode(text.encode("utf-8")).decode()}
        if old and old.get("sha"):
            body["sha"] = old["sha"]
        gh.request("PUT", f"/repos/{gh.repo}/contents/{urllib.parse.quote(path)}", body)
    checks = "\n".join(f"- {c['item']}: {c['status']}. {c['note']}" for c in p.get("checks") or [])
    text = (f"Adds the **{p['title']}** section to the hub and switches it on: {p['tagline']}\n\n"
            f"Made by the launcher. Starter records: {len(json.loads(files[f'topics/{p['id']}/records.json'])['records'])}, "
            "each sourced to its standard ontology term. The nightly checks, drafts and backfill run for this section "
            "from the next night.\n\nChecks:\n" + checks +
            "\n\n- [ ] **Ship it**: tick when you are done here. The pull request is then brought up to date, tested and "
            "merged for you.\n")
    existing = gh.get(f"/pulls?head={gh.repo.split('/')[0]}:{branch}&state=open") or []
    if existing:
        return existing[0]["html_url"]
    pr = gh.request("POST", f"/repos/{gh.repo}/pulls", {"title": f"Launcher: add the {p['title']} section",
                                                         "head": branch, "base": "main", "body": text})
    return pr["html_url"]


# ---- control page -------------------------------------------------------------------------------------------------

def status(gh: GitHub) -> dict:
    """The control page: every hub section with its records, open review pull requests and the last nightly run.
    Each part is read on its own, so one failing lookup never blanks the page."""
    out = {"sections": [], "nightly": None, "errors": []}
    try:
        hub = yaml.safe_load(gh.file("hub.yaml") or "") or {}
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"hub.yaml: {exc}")
        hub = {}
    try:
        prs = gh.get("/pulls?state=open&per_page=100") or []
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"pull requests: {exc}")
        prs = []
    main_id = hub.get("legacy_root")
    for s in hub.get("sections") or []:
        row = {"id": s.get("id"), "enabled": bool(s.get("enabled", True)), "records": None, "reviews": []}
        try:
            data = json.loads(gh.file(s["records"]) or "{}")
            row["records"] = len(data.get("records", data) if isinstance(data, dict) else data)
        except Exception as exc:  # noqa: BLE001
            out["errors"].append(f"{s.get('id')} records: {exc}")
        tag = None if s.get("id") == main_id else f"[{s.get('id')}]"
        for pr in prs:
            title = pr.get("title") or ""
            if title.startswith("Nightly proposals") and ((tag and f" {tag} " in title) or (not tag and " [" not in title)):
                row["reviews"].append({"number": pr["number"], "title": title, "url": pr.get("html_url")})
        out["sections"].append(row)
    try:
        runs = (gh.get("/actions/workflows/nightly.yml/runs?per_page=1") or {}).get("workflow_runs") or []
        if runs:
            out["nightly"] = {"when": runs[0].get("created_at"), "result": runs[0].get("conclusion") or runs[0].get("status"),
                              "url": runs[0].get("html_url")}
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"nightly run: {exc}")
    return out


def _post_json(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))
