"""End-to-end test of the launcher app: the real server and screens in a headless browser, with stand-ins for the
model server, the Ontology Lookup Service and GitHub. Covers Connect, step 1 (propose, edit, re-check), step 5 (the
pull request) and the Sections page, plus the failure path (model server down)."""
import base64
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pw = pytest.importorskip("playwright.sync_api")

from launcher import engine, server, store  # noqa: E402

ANSWER = {"title": "Visceral Fat Atlas", "tagline": "An open map of visceral fat.", "subject": "visceral fat",
          "central": {"name": "visceral fat", "kind": "anatomy", "code": "UBERON:0035818"},
          "related": [{"name": "abdominal obesity", "kind": "related_condition", "code": "HP:0012743", "relation": "related_to"}],
          "trials_query": "visceral fat", "paper_terms": ["visceral fat"], "urgent_care": {"text": "", "source_url": ""}}
TERMS = {"UBERON%3A0035818": {"label": "visceral fat", "synonyms": [], "description": ["Fat around the organs."]},
         "HP%3A0012743": {"label": "Abdominal obesity", "synonyms": [], "description": ["Excess abdominal fat."]}}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("LAUNCHER_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("LAUNCHER_NO_KEYCHAIN", "1")
    secrets = {}
    monkeypatch.setattr(store, "get_secret", lambda n: secrets.get(n, ""))
    monkeypatch.setattr(store, "set_secret", lambda n, v: secrets.__setitem__(n, v))
    state = {"model_up": True, "pr": None, "puts": []}

    def post(url, body, headers):
        if not state["model_up"]:
            raise OSError("connection refused")
        text = body["messages"][0]["content"]
        return {"choices": [{"message": {"content": '{"ok": true}' if '"ok"' in text else json.dumps(ANSWER)}}]}
    real_ask = engine.ask_model
    monkeypatch.setattr(engine, "ask_model", lambda prompt, base_url, model, api_key="", post_=None: real_ask(prompt, base_url, model, api_key, post=post))

    def ols(url):
        for k, v in TERMS.items():
            if k in url:
                return {"_embedded": {"terms": [v]}}
        return {"_embedded": {"terms": []}}
    monkeypatch.setattr(server, "Http", lambda: type("H", (), {"get_json": staticmethod(ols)})())

    def gh_request(self, method, path, body=None):
        if path.endswith("/repos/o/atlas") or path == "/repos/o/atlas":
            return {"full_name": "o/atlas"}
        if "/contents/" in path and method == "GET" and "ref=main" in path:
            name = path.split("/contents/")[1].split("?")[0].replace("%2F", "/")
            f = ROOT / name
            return {"content": base64.b64encode(f.read_bytes()).decode()} if f.is_file() else None
        if method == "GET" and path.endswith("/git/ref/heads/main"):
            return {"object": {"sha": "abc"}}
        if method == "GET":
            return [] if "/pulls" in path else None
        if method == "PUT":
            state["puts"].append(path)
            return {}
        if method == "POST" and path.endswith("/pulls"):
            state["pr"] = body
            return {"html_url": "https://github.com/o/atlas/pull/7"}
        return {}
    monkeypatch.setattr(engine.GitHub, "_request", gh_request)
    monkeypatch.setattr(engine.GitHub, "__init__", lambda self, repo, token, request=None: (setattr(self, "repo", repo), setattr(self, "token", token), setattr(self, "request", lambda m, p, b=None: gh_request(self, m, p, b)))[0])
    server.PROPOSAL.clear() if isinstance(server.PROPOSAL, dict) else None
    server.PROPOSAL = {}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/", state
    srv.shutdown()


def test_whole_flow_in_the_browser(app):
    url, state = app
    with pw.sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if Path("/usr/bin/google-chrome").exists() else p.chromium.launch()
        page = b.new_page()
        page.goto(url + "#connect")
        page.fill("#mu", "http://localhost:1234/v1")
        page.fill("#mn", "some-model")
        page.fill("#rp", "o/atlas")
        page.fill("#gk", "key-value")
        page.click("#save")
        page.wait_for_selector("text=GitHub repository reachable", timeout=15000)
        assert page.is_visible("text=Model answers")
        page.click("a[data-nav=new]")
        page.fill("#tp", "visceral fat")
        page.fill("#sid", "visceral-fat")
        page.click("#propose")
        page.wait_for_selector("text=Review the proposal", timeout=15000)
        assert page.input_value("#p-title") == "Visceral Fat Atlas"
        assert page.locator("td", has_text="exact").count() == 2
        page.fill("#p-tagline", "Edited tagline.")
        page.click("#recheck")
        page.wait_for_selector("#build", timeout=15000)
        page.click("#build")
        page.wait_for_selector("text=Pull request opened", timeout=15000)
        assert state["pr"]["title"] == "Launcher: add the Visceral Fat Atlas section"
        assert "- [ ] **Ship it**" in state["pr"]["body"] and len(state["puts"]) == 4
        page.click("a[data-nav=sections]")
        page.wait_for_selector("text=Open reviews", timeout=15000)
        assert page.is_visible("text=tinnitus")
        b.close()


def test_model_down_shows_the_reason_and_the_log(app):
    url, state = app
    state["model_up"] = False
    store.save({"model_url": "http://localhost:1234/v1", "model_name": "m", "repo": "o/atlas"})
    with pw.sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if Path("/usr/bin/google-chrome").exists() else p.chromium.launch()
        page = b.new_page()
        page.goto(url + "#new")
        page.fill("#tp", "visceral fat")
        page.click("#propose")
        page.wait_for_selector("[role=alert]", timeout=15000)
        assert "did not answer" in page.inner_text("[role=alert]")
        assert page.is_visible("text=Show technical log")
        b.close()


def test_server_refuses_other_hosts_and_missing_token(app):
    import urllib.error
    import urllib.request
    url, _ = app
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(url + "api/status")
    assert e.value.code == 403
    req = urllib.request.Request(url + "api/status", headers={"Host": "evil.example", "X-Launcher-Token": server.TOKEN})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403
