# Marketplace Listing Monitor

A configurable Python workflow that parses marketplace listings, filters already delivered items and sends Telegram notifications. Collection, delivery and persisted state are separate modules.

## Reliability model

Only a successful notification is recorded as delivered. Failed sends remain eligible after a restart. State writes use a temporary file and atomic replacement; corrupt state stops initialization instead of silently re-sending all records. Duplicate IDs in the same page are collapsed. Telegram notifier construction makes no network requests.

This is at-least-once delivery: a process crash after Telegram accepts a message but before state is saved can cause a duplicate. Retention is bounded by `max_seen_listings`; evicted records may be sent again. Run one worker per state file.

## Run locally

Requires Python 3.12+. From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

On macOS/Linux activate with `source .venv/bin/activate`.

```powershell
Copy-Item config.json.example config.json
# Edit the search URL for an authorized source.
$env:TELEGRAM_BOT_TOKEN = 'your-token'
$env:TELEGRAM_CHAT_ID = 'your-chat-id'
python main.py --test
# Continuous polling:
python main.py
```

Set up your own Telegram bot and explicitly select its destination chat. `--test` performs a real collection and may send messages; `python -m pytest -q` is the offline check. Optional browser parsing requires a separate `pip install playwright` and `python -m playwright install chromium`.

Data comes from the configured listing page. Successful deliveries are stored locally under `data/`; logs under `logs/`. Tokens can be supplied through environment variables instead of stored in JSON. Credentials, delivery history and logs are excluded from the repository.

## Verification and limits

Ten offline tests cover retry after notification failure, persistence across restarts, duplicate handling, corrupt state, notification error redaction and empty-page parsing. No Telegram messages or live marketplace requests were made during release verification. Marketplace markup, anti-automation rules and account access can change; verify permitted access and current parsing before unattended use. No bypass of site restrictions is provided or promised.

See [the engineering log](docs/ENGINEERING_LOG.md). Author: Aizaz Haider Goraya.

## Collection outcomes

An explicitly recognized empty catalog keeps polling; request failures and unrecognized HTML raise collection errors. Configure `scraping.empty_state_selector` for the permitted source markup. Unknown HTML is never silently counted as successful empty data. Listing links are derived from the configured source host and cross-host links are rejected. Positive parser and seven-idle-cycle regression cases are included.
