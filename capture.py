#!/usr/bin/env python3
"""Drive a real browser through a recording MITM proxy and save the evidence.

Outputs in ./out:
  screenshot.png   full-page render of the target URL
  flows.jsonl      one JSON object per proxied request/response
  summary.json     what ran and what came back
  proxy.log        proxy stdout/stderr, for diagnosis when it fails
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

URL = os.environ.get("TARGET_URL", "https://example.com")
PORT = int(os.environ.get("PROXY_PORT", "8080"))
OUT = Path("out")
OUT.mkdir(exist_ok=True)
FLOWS = OUT / "flows.jsonl"
LOG = OUT / "proxy.log"

ADDON = r'''
import json, os
from mitmproxy import http

PATH = os.environ["FLOW_PATH"]

def response(flow: http.HTTPFlow) -> None:
    resp = flow.response
    rec = {
        "method": flow.request.method,
        "url": flow.request.pretty_url,
        "status": resp.status_code if resp else None,
        "request_headers": dict(flow.request.headers),
        # The body is where a POST or a PATCH carries its parameters. Without it the log answers
        # "which query names were in the URL" and cannot answer "which fields were in the call" -
        # the half of the surface a bundle never shows, and the reason every parameter list this
        # estate produced was guessed from a name. Truncated: a flow file is evidence, not a store.
        "request_body": (flow.request.get_text(strict=False) or "")[:2000],
        "query": dict(flow.request.query),
        "response_headers": dict(resp.headers) if resp else {},
        "response_preview": (resp.get_text(strict=False) or "")[:400] if resp else "",
    }
    with open(PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
'''

addon_path = OUT / "recorder.py"
addon_path.write_text(ADDON, encoding="utf-8")


def proxy_command():
    """mitmproxy ships a mitmdump console script; newer releases have no -m module."""
    exe = shutil.which("mitmdump")
    if exe:
        return [exe]
    return [sys.executable, "-c", "from mitmproxy.tools.main import mitmdump; mitmdump()"]


def port_open(port, timeout=40.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.5)
    return False


env = dict(os.environ, FLOW_PATH=str(FLOWS.resolve()))
log_handle = LOG.open("w", encoding="utf-8")
proxy = subprocess.Popen(
    proxy_command() + ["-q", "-p", str(PORT), "-s", str(addon_path)],
    env=env,
    stdout=log_handle,
    stderr=subprocess.STDOUT,
)

status = None
title = ""
shot = OUT / "screenshot.png"
try:
    if not port_open(PORT):
        log_handle.flush()
        print("--- proxy.log ---")
        print(LOG.read_text(encoding="utf-8", errors="replace")[-2000:])
        raise SystemExit("proxy did not start on port %d" % PORT)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False, args=["--ignore-certificate-errors", "--no-sandbox"]
        )
        context = browser.new_context(
            proxy={"server": "http://127.0.0.1:%d" % PORT},
            ignore_https_errors=True,
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        response = page.goto(URL, wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)
        title = page.title()
        page.screenshot(path=str(shot), full_page=True)
        browser.close()
    status = response.status if response is not None else None
finally:
    proxy.terminate()
    try:
        proxy.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proxy.kill()
    log_handle.close()

flows = []
if FLOWS.exists():
    flows = [json.loads(line) for line in FLOWS.read_text(encoding="utf-8").splitlines() if line.strip()]

summary = {
    "target_url": URL,
    "http_status": status,
    "page_title": title,
    "screenshot_bytes": shot.stat().st_size if shot.exists() else 0,
    "flow_count": len(flows),
    "first_flow": flows[0] if flows else None,
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2)[:2000])

if not flows:
    raise SystemExit("no proxied flows recorded")
