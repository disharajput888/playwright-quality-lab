# Relay · Playwright Quality Lab
**Personal portfolio project · Python / Playwright / REST API automation**

An original local support-ticket application and automated quality suite covering browser workflows, HTTP contracts, negative paths, and UI-to-API consistency. It was created with AI-assisted development as a study and portfolio exercise, not as client or employer work.

## Highlights

- **9 tests**: six browser/integration scenarios and three direct API scenarios.
- Accessible role and label locators, web-first assertions, and reusable test helpers.
- Isolated ephemeral local server and browser context for each test.
- Playwright traces for browser debugging, including screenshots and DOM snapshots.
- Browser selection via environment variable (Chromium by default); CI runs Chromium and Firefox separately.
- Self-contained local JSON API: no credentials, external test site, database, or paid service needed.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest -v
```

On Linux, use `python -m playwright install --with-deps chromium` if system libraries are missing. For API-only testing (no browser installation), run `python -m unittest -v test_quality.ApiTests`.

Preview the demo app: `python app.py` and open http://localhost:8000.

Open a trace after the browser tests: `python -m playwright show-trace artifacts/test_ui_creates_ticket.zip`.

## Coverage

| Area | Scenarios |
| --- | --- |
| UI | Create ticket, missing title validation, resolve/reopen, status filtering |
| API | Create/list contract, invalid payloads, missing resource / invalid status |
| Integration | UI-created ticket visible in API, API change visible after browser reload |
| Responsive | Create ticket with a mobile viewport |

## Structure

```
app.py          Local HTTP server and JSON API
index.html      Original demo support desk interface
test_quality.py Browser and API test scenarios
requirements.txt
.github/workflows/quality.yml
```

## Verification

All three Playwright API tests passed in the development environment. Browser tests are included but could not be run locally because this environment lacks a working browser executable. GitHub Actions is configured to execute the complete suite with installed browsers; consult the Actions tab for actual results.

The demo uses in-memory data and is not a production support system; authentication and database integration are intentionally out of scope.
