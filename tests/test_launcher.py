"""Tests for the launcher engine (launcher/engine.py) and the hub-wide editor settings. No network: stand-ins for the
model server, the Ontology Lookup Service and GitHub."""
import base64
import json
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "site"))
import build_site  # noqa: E402
from kgkit import audit, hub  # noqa: E402
from kgkit.common import load_config  # noqa: E402
from launcher import engine as E  # noqa: E402

ANSWER = {"title": "Visceral Fat Atlas", "tagline": "An open map of visceral fat.", "subject": "visceral fat",
          "central": {"name": "visceral fat", "kind": "anatomy", "code": "UBERON:0035818"},
          "related": [{"name": "abdominal obesity", "kind": "related_condition", "code": "HP:0012743", "relation": "related_to"},
                      {"name": "invented thing", "kind": "related_condition", "code": "HP:9999999"},
                      {"name": "no code at all", "kind": "related_condition", "code": ""}],
          "trials_query": "visceral fat", "paper_terms": ["visceral fat", "visceral adipose"],
          "urgent_care": {"text": "", "source_url": ""}}
TERMS = {"UBERON%3A0035818": {"label": "visceral fat", "synonyms": ["visceral adipose tissue"], "description": ["Fat stored around the organs."]},
         "HP%3A0012743": {"label": "Abdominal obesity", "synonyms": [], "description": ["Excess fat in the abdomen."]},
         "MONDO%3A0005148": {"label": "type 2 diabetes mellitus", "synonyms": ["type 2 diabetes"], "description": ["A diabetes."]}}


def ols(url):
    for k, v in TERMS.items():
        if k in url:
            return {"_embedded": {"terms": [v]}}
    return {"_embedded": {"terms": []}}


def checked(answer=ANSWER, **kw):
    return E.check(E.propose("visceral fat", lambda prompt: answer, section_id="visceral-fat", **kw), ols)


def test_model_call_reads_a_json_answer_and_explains_failures():
    seen = {}
    def post(url, body, headers):
        seen.update(url=url, auth=headers.get("Authorization"))
        return {"choices": [{"message": {"content": "Here you go:\n```json\n" + json.dumps(ANSWER) + "\n```"}}]}
    got = E.ask_model("p", "http://localhost:1234/v1/", "m", "k", post=post)
    assert got["title"] == "Visceral Fat Atlas" and seen == {"url": "http://localhost:1234/v1/chat/completions", "auth": "Bearer k"}
    with pytest.raises(E.LauncherError, match="No model is set"):
        E.ask_model("p", "", "m")
    with pytest.raises(E.LauncherError, match="did not answer"):
        E.ask_model("p", "http://x/v1", "m", post=lambda *a: (_ for _ in ()).throw(OSError("refused")))
    with pytest.raises(E.LauncherError, match="did not answer with a proposal"):
        E.ask_model("p", "http://x/v1", "m", post=lambda *a: {"choices": [{"message": {"content": "sorry"}}]})


def test_proposal_is_cleaned_and_bad_codes_are_dropped():
    p = E.propose("visceral fat", lambda prompt: {**ANSWER, "related": [{"name": "x", "code": "not a code"}]}, section_id="visceral-fat")
    assert p["id"] == "visceral-fat" and p["prefix"] == "vf" and p["related"][0]["code"] == ""
    assert E.propose("Long COVID", lambda prompt: {})["id"] == "long-covid"        # every field present even if the model says nothing
    with pytest.raises(E.LauncherError, match="Type the topic"):
        E.propose("", lambda prompt: {})


def test_codes_are_graded_exact_close_or_not_found():
    c = checked()
    st = {x["item"]: x["status"] for x in c["checks"]}
    assert st == {"visceral fat": "exact", "abdominal obesity": "exact", "invented thing": "not found", "no code at all": "no code"}
    assert c["ready"]                                     # side records without a valid code are left out, not blocking
    close = checked({**ANSWER, "central": {"name": "belly fat", "kind": "anatomy", "code": "UBERON:0035818"}})
    assert close["checks"][0]["status"] == "close" and close["central"]["match"] == "close"
    missing = checked({**ANSWER, "central": {"name": "visceral fat", "kind": "anatomy", "code": "UBERON:0000000"}})
    assert not missing["ready"]                           # the central record needs a real code


def test_medical_condition_needs_urgent_care_wording_from_a_public_health_source():
    cond = {**ANSWER, "central": {"name": "type 2 diabetes", "kind": "condition", "code": "MONDO:0005148"}}
    assert not checked(cond)["ready"]
    bad = {**cond, "urgent_care": {"text": "Call 112 if ...", "source_url": "https://example.com/blog"}}
    assert not checked(bad)["ready"]
    good = checked({**cond, "urgent_care": {"text": "Call 112 if ...", "source_url": "https://www.nhs.uk/conditions/type-2-diabetes/"}})
    assert good["ready"] and good["checks"][-1]["status"] == "to confirm"


def test_section_files_pass_the_engine_and_the_audit():
    files = E.section_files(checked(), ROOT, "2026-11-30")
    assert set(files) == {"topics/visceral-fat/kit.yaml", "topics/visceral-fat/records.json", "hub.yaml",
                          "topics/visceral-fat/fields.yaml"}
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for name in ("kit.tinnitus.yaml", "fields.tinnitus.yaml", "records/tinnitus.records.json"):
            (t / name).parent.mkdir(parents=True, exist_ok=True)
            (t / name).write_text((ROOT / name).read_text())
        for path, text in files.items():
            (t / path).parent.mkdir(parents=True, exist_ok=True)
            (t / path).write_text(text)
        data = hub.load(t / "hub.yaml")
        assert [s["id"] for s in hub.enabled(data)] == ["tinnitus", "visceral-fat"]
        cfg = load_config(t / "topics/visceral-fat/kit.yaml")
        assert cfg["site"]["title"] == "Visceral Fat Atlas" and cfg["site"]["test_site"] is True
        assert cfg["feeds"]["trials"]["condition_record"] == "vf:visceral-fat" and "devices" not in cfg["feeds"]
        assert len(cfg["fields"]) == 13 and cfg["extraction"]["test_trials"] == []
        recs = json.loads((t / "topics/visceral-fat/records.json").read_text())["records"]
        assert [r["id"] for r in recs] == ["vf:visceral-fat", "vf:abdominal-obesity"]
        issues = audit.run(recs, cfg, t / "reports") if hasattr(audit, "run") else None
        if issues is not None:
            assert not issues.get("held_records"), issues
        assert cfg["site"]["base_url"].endswith("/visceral-fat")
        leftover = [ln for ln in (t / "topics/visceral-fat/kit.yaml").read_text().lower().splitlines()
                    if "tinnitus" in ln and not ln.strip().startswith(("base_url", "repo_url"))]
        assert leftover == []          # nothing of the main topic leaks in (the shared site and repository addresses aside)


def test_section_files_refuse_an_unchecked_proposal():
    with pytest.raises(E.LauncherError, match="block the first build"):
        E.section_files({**checked(), "ready": False}, ROOT)


class FakeGitHub:
    def __init__(self):
        self.calls, self.files = [], {"main:hub.yaml": (ROOT / "hub.yaml").read_text()}

    def __call__(self, method, path, body=None):
        self.calls.append((method, path))
        if method == "GET" and path.endswith("/git/ref/heads/main"):
            return {"object": {"sha": "abc"}}
        if method == "GET" and "/git/ref/heads/launcher/" in path:
            return None
        if method == "GET" and "/contents/" in path:
            return None
        if method == "GET" and "/pulls?head=" in path:
            return []
        if method == "PUT":
            self.files[path] = base64.b64decode(body["content"]).decode()
            return {}
        if method == "POST" and path.endswith("/pulls"):
            self.pr = body
            return {"html_url": "https://github.com/o/r/pull/99"}
        return {}


def test_first_build_opens_one_pull_request_with_every_file():
    fake = FakeGitHub()
    gh = E.GitHub("o/r", "t", request=fake)
    c = checked()
    url = E.open_pull_request(gh, c, E.section_files(c, ROOT, "2026-11-30"), "2026-11-30")
    assert url.endswith("/pull/99")
    assert ("POST", "/repos/o/r/git/refs") in fake.calls
    assert sum(1 for m, _ in fake.calls if m == "PUT") == 4
    assert "- [ ] **Ship it**" in fake.pr["body"] and fake.pr["base"] == "main"
    assert not any(m == "PUT" and "main" in p.split("?")[0].split("/")[-1] for m, p in fake.calls)  # never writes main


def test_github_needs_a_repository_and_a_key():
    with pytest.raises(E.LauncherError, match="owner/name"):
        E.GitHub("nope", "t")
    with pytest.raises(E.LauncherError, match="No GitHub key"):
        E.GitHub("o/r", "")


def test_control_page_survives_a_failing_lookup():
    def req(method, path, body=None):
        if "contents/hub.yaml" in path:
            return {"content": base64.b64encode((ROOT / "hub.yaml").read_text().encode()).decode()}
        if "contents/records" in path:
            return {"content": base64.b64encode(b'{"records": [1, 2, 3]}').decode()}
        if "contents/topics" in path:
            raise OSError("boom")
        if path.endswith("/pulls?state=open&per_page=100"):
            return [{"number": 5, "title": "Nightly proposals 2026-12-01 (3)", "html_url": "u5"},
                    {"number": 6, "title": "Nightly proposals [visceral-fat] 2026-12-01 (2)", "html_url": "u6"}]
        if "nightly.yml/runs" in path:
            return {"workflow_runs": [{"created_at": "2026-11-30T10:20:00Z", "conclusion": "success", "html_url": "r"}]}
        return None
    st = E.status(E.GitHub("o/r", "t", request=req))
    rows = {r["id"]: r for r in st["sections"]}
    assert rows["tinnitus"]["records"] == 3 and [x["number"] for x in rows["tinnitus"]["reviews"]] == [5]
    assert [x["number"] for x in rows["visceral-fat"]["reviews"]] == [6] and rows["visceral-fat"]["records"] is None
    assert st["nightly"]["result"] == "success" and any("visceral-fat" in e for e in st["errors"])


def test_hub_has_one_editor_with_screens_for_every_section(tmp_path):
    data = hub.load()
    for s in data["sections"]:
        s["enabled"] = True
    out = tmp_path / "public"
    build_site.build_hub(data, out, None, "2026-11-30")
    cfg = yaml.safe_load((out / "admin" / "config.yml").read_text())
    files = [c["files"][0]["file"] for c in cfg["collections"]]
    assert files[:3] == ["records/tinnitus.records.json", "fields.tinnitus.yaml", "topics/visceral-fat/records.json"]
    assert not (out / "tinnitus" / "admin").exists()                         # no second editor inside a section
    headers = (out / "_headers").read_text()
    assert "/admin/*\n  ! Content-Security-Policy" in headers                 # the editor's own policy is in place
    assert "admin" not in (out / "_redirects").read_text()


def test_launcher_code_is_publish_clean():
    import re
    text = (ROOT / "launcher" / "engine.py").read_text()
    assert not re.search(r"/Users/|/home/[a-z]|192\.168\.|100\.\d+\.\d+\.\d+|ghp_|github_pat_", text)
