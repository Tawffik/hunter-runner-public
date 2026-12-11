#!/usr/bin/env python3
"""Drive a real browser through a recording MITM proxy and save the evidence.

Outputs in ./out:
  screenshot.png   full-page render of the target URL
  flows.jsonl      one JSON object per proxied request/response
  summary.json     what ran and what came back
"""
import json
import os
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
        "response_headers": dict(resp.headers) if resp else {},
        "response_preview": (resp.get_text(strict=False) or "")[:400] if resp else "",
    }
    with open(PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
'''

addon_path = OUT / "recorder.py"
addon_path.write_text(ADDON, encoding="utf-8")

env = dict(os.environ, FLOW_PATH=str(FLOWS.resolve()))
proxy = subprocess.Popen(
    [sys.executable, "-m", "mitmdump", "-q", "-p", str(PORT), "-s", str(addon_path)],
    env=env,
)


def port_open(port, timeout=40.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.5)
    return False


status = None
title = ""
shot = OUT / "screenshot.png"
try:
    if not port_open(PORT):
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
