# hunter-runner-public

Browser plus recording proxy runtime on GitHub-hosted runners. This repo is a build-and-test bed for the harness itself, not a hunting platform.

`hunter-proof.yml` starts a headed Chromium under Xvfb, routes it through mitmdump, opens one URL, and uploads two artifacts:

- `screenshot` - full-page PNG of the page
- `proxy-flows` - one JSON line per proxied request and response (method, URL, status, headers, body preview)

## Run it

Actions -> hunter-proof -> Run workflow, type a URL. The Actions page works in a phone browser, so a run can be started from a phone with no laptop.

## Terms: build and test only

GitHub's terms for Actions bar activity unrelated to the development, testing, deployment or publication of the repository, and bar headless remote-desktop use. Driving a programme target through a runner to hunt is out of terms even where it technically runs, and it also puts target data in public logs and artifacts.

So: use this repo to prove the harness builds and captures correctly, against example.com, python.org or anything equally publishable. Do not point it at a target. Real hunting runs belong on a host you control, not on GitHub Actions.

## Cost

- Public repos: standard GitHub-hosted runners are free and unlimited.
- Private repos: metered against the plan's included compute usage ($12 per month on GitHub Free, about 2,000 Linux minutes at $0.006). This account's included usage ran out in December 2026, so private-repo runs were refused until the cycle resets.
