# hunter-runner-public

Browser plus recording proxy runtime on GitHub-hosted runners. No server, no home quota, nothing that dies with a reboot.

`hunter-proof.yml` starts a headed Chromium under Xvfb, routes it through mitmdump, opens one URL, and uploads two artifacts:

- `screenshot` - full-page PNG of the page
- `proxy-flows` - one JSON line per proxied request and response (method, URL, status, headers, body preview)

## Run it

Actions -> hunter-proof -> Run workflow, type a URL. The Actions page works in a phone browser, so a run can be started from a phone with no laptop.

## Cost

- Public repos: standard GitHub-hosted runners are free and unlimited.
- Private repos: metered against the plan's included compute usage ($12 per month on GitHub Free, about 2,000 Linux minutes at $0.006). This account's included usage ran out in December 2026, so private-repo runs were refused until the cycle resets.

## Where a real run must go

A public repo means public Actions logs and public artifacts. Every URL, header and screenshot becomes readable by anyone.

- Harness work and demo runs (example.com, python.org, anything publishable): this repo.
- Real target work: the private repo `Tawffik/hunter-runner`, which holds the same two files, once the Actions allowance is available; or a self-hosted runner.

Never point a real target at this repository.
