#!/usr/bin/env python3
"""Hand ax/lightsage-bundle.json to Lightsage, only when the user asks.

    python3 connect.py start ax/lightsage-bundle.json
    python3 connect.py wait

`start` sends the bundle to Lightsage's agent connect endpoint and prints the
link and code for the user to approve. If that endpoint isn't available, it
prints the page where the user can upload the file instead. If Lightsage
refuses the bundle, it prints what to fix and exits 1. It prints one JSON line:

    {"mode": "connect", "connect_url": "...", "user_code": "ABCD-1234"}
    {"mode": "upload", "url": "...", "file": "ax/lightsage-bundle.json"}
    {"status": "invalid", "problems": ["evals[7].covers: ..."]}

`wait` polls until the user approves or denies, or the link expires. On
approval it saves the API key to ~/.config/lightsage/api-key (readable only
by the user, never printed) and prints the workspace link and MCP URL.

--api changes the Lightsage API address (for tests).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from http.client import HTTPException
from typing import Any, Optional
from urllib import error, parse, request

API = "https://api.lightsage.com"
UPLOAD_URL = "https://app.lightsage.com/welcome/openax"
# Every link the skill gives people to Lightsage carries these, plus a utm_content
# naming where the link was shown. README.md, SKILL.md and references/report.md
# write the same values out by hand; tests/test_repo.py checks they match.
UTM = {"utm_source": "openax", "utm_medium": "skill", "utm_campaign": "openax"}
STATE = os.path.join("ax", ".connect.json")
KEY_PATH = os.path.join("~", ".config", "lightsage", "api-key")
VERSION = "0.2.3"


def with_utm(url: str, content: str) -> str:
    """Return url with the OpenAX UTMs added, keeping every other parameter as it was."""
    parts = parse.urlsplit(url)
    tags = {**UTM, "utm_content": content}
    query = [(k, v) for k, v in parse.parse_qsl(parts.query, keep_blank_values=True) if k not in tags]
    return parse.urlunsplit(parts._replace(query=parse.urlencode(query + list(tags.items()))))


def upload_url(domain: str) -> str:
    """The page where the user imports ax/lightsage-bundle.json themselves."""
    return with_utm(f"{UPLOAD_URL}?{parse.urlencode({'domain': domain})}", "import_link")


def _call(method: str, url: str, body: Optional[dict[str, Any]] = None) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode() if body is not None else None
    req = request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "User-Agent": f"openax/{VERSION}"})
    try:
        with request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except error.HTTPError as exc:
        try:
            payload = json.loads(exc.read() or b"{}")
        except ValueError:
            payload = {}
        exc.close()
        return exc.code, payload


def _write_private(path: str, text: str) -> None:
    """Write a file only the user can read, from the moment it exists."""
    with open(path, "w", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as fh:
        os.chmod(path, 0o600)  # a file from an earlier run keeps its own mode until here
        fh.write(text)


def start(bundle_path: str, api: str = API) -> dict[str, Any]:
    with open(bundle_path, encoding="utf-8") as fh:
        bundle = json.load(fh)
    upload = {"mode": "upload", "url": upload_url(bundle.get("brand", {}).get("domain", "")),
              "file": bundle_path}
    try:
        status, payload = _call("POST", f"{api}/v2/connect",
                                {"bundle": bundle, "client": {"name": "openax", "version": VERSION}})
    except (error.URLError, OSError, ValueError):
        return upload
    detail = payload.get("detail")
    if status == 400 and isinstance(detail, dict) and detail.get("errors"):
        return {"status": "invalid",
                "problems": [f"{e.get('field')}: {e.get('message')}" for e in detail["errors"]]}
    if status in (404, 405, 501) or not payload.get("poll_token"):
        return upload
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    _write_private(STATE, json.dumps({"api": api, "poll_token": payload["poll_token"],
                                      "interval": payload.get("interval", 5),
                                      "expires_in": payload.get("expires_in", 1800)}))
    return {"mode": "connect", "connect_url": with_utm(payload["connect_url"], "connect_code"),
            "user_code": payload["user_code"]}


def wait(timeout: Optional[float] = None) -> dict[str, Any]:
    with open(STATE, encoding="utf-8") as fh:
        state = json.load(fh)
    interval = float(state.get("interval", 5))
    deadline = time.time() + (timeout if timeout is not None else state.get("expires_in", 1800))
    while time.time() < deadline:
        try:
            _status, payload = _call("GET", f"{state['api']}/v2/connect/{state['poll_token']}")
        except (OSError, HTTPException, ValueError):
            payload = {}  # one failed poll doesn't end the wait
        result = payload.get("status")
        if result == "slow_down":
            interval += 5
        elif result == "approved":
            done = {"status": "approved", "app_url": payload.get("app_url"), "mcp_url": payload.get("mcp_url")}
            if not payload.get("api_key"):
                # The key is sent once; the reply that carried it never arrived.
                os.remove(STATE)
                return {**done, "key_file": None,
                        "message": "The import worked, but the API key didn't arrive. Create one in Lightsage under Settings, API Keys."}
            key_path = os.path.expanduser(KEY_PATH)
            os.makedirs(os.path.dirname(key_path), exist_ok=True)
            _write_private(key_path, payload["api_key"] + "\n")
            os.remove(STATE)
            return {**done, "key_file": KEY_PATH}
        elif result in ("denied", "expired"):
            os.remove(STATE)
            return {"status": result}
        time.sleep(interval)
    if timeout is None:
        os.remove(STATE)
    return {"status": "expired"}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default=API)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("start").add_argument("bundle")
    sub.add_parser("wait")
    args = parser.parse_args(argv)
    result = start(args.bundle, args.api) if args.cmd == "start" else wait()
    print(json.dumps(result))
    return 0 if result.get("status", "ok") in ("ok", "approved") else 1


if __name__ == "__main__":
    sys.exit(main())
