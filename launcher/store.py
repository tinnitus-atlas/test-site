"""Settings and secrets for the launcher.

Plain settings (model server address, model name, repository) live in a JSON file in the app's own folder. Keys
(the GitHub key, an optional model key) live in the macOS keychain, never in a file. On a server without a keychain,
keys come from environment variables (LAUNCHER_GITHUB_KEY, LAUNCHER_MODEL_KEY) set by the service.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

SERVICE = "atlas-launcher"
SECRET_ENV = {"github_key": "LAUNCHER_GITHUB_KEY", "model_key": "LAUNCHER_MODEL_KEY", "site_key": "LAUNCHER_SITE_KEY",
              "drafter_key": "LAUNCHER_DRAFTER_KEY"}
PLAIN = ("model_url", "model_name", "repo")


def app_dir() -> Path:
    if os.environ.get("LAUNCHER_HOME"):
        d = Path(os.environ["LAUNCHER_HOME"])
    elif platform.system() == "Darwin":
        d = Path.home() / "Library" / "Application Support" / "Atlas Launcher"
    else:
        d = Path.home() / ".config" / "atlas-launcher"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _keychain() -> bool:
    return platform.system() == "Darwin" and shutil.which("security") is not None and not os.environ.get("LAUNCHER_NO_KEYCHAIN")


def load() -> dict:
    f = app_dir() / "settings.json"
    try:
        data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        data = {}
    return {k: str(data.get(k) or "") for k in PLAIN}


def save(values: dict) -> dict:
    cur = load()
    for k in PLAIN:
        if k in values:
            cur[k] = str(values[k] or "").strip()
    f = app_dir() / "settings.json"
    f.write_text(json.dumps(cur, indent=1), encoding="utf-8")
    os.chmod(f, 0o600)
    return cur


def get_secret(name: str) -> str:
    if name not in SECRET_ENV:
        raise KeyError(name)
    if os.environ.get(SECRET_ENV[name]):
        return os.environ[SECRET_ENV[name]]
    if _keychain():
        r = subprocess.run(["security", "find-generic-password", "-s", SERVICE, "-a", name, "-w"],
                           capture_output=True, text=True, timeout=20)
        return r.stdout.strip() if r.returncode == 0 else ""
    return ""


def set_secret(name: str, value: str) -> None:
    if name not in SECRET_ENV:
        raise KeyError(name)
    if not _keychain():
        raise RuntimeError(f"No keychain on this computer: set {SECRET_ENV[name]} in the service's environment instead.")
    subprocess.run(["security", "delete-generic-password", "-s", SERVICE, "-a", name], capture_output=True, timeout=20)
    if value:
        r = subprocess.run(["security", "add-generic-password", "-s", SERVICE, "-a", name, "-w", value, "-U"],
                           capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            raise RuntimeError("The keychain refused to save the key: " + (r.stderr.strip() or "no reason given"))
