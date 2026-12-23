# ReAttempt AI

A multilingual NDR desk for the Dellivery sandbox. A local, rule-based conversational agent extracts structured changes and asks for confirmation. No model credentials or third-party prompts. Python 3.12, private Vercel Blob snapshots or PostgreSQL in production, SQLite locally and a responsive HTML/JS client.

## Run

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest
ENABLE_EVAL=1 python -m api.index
```

Visit http://127.0.0.1:8000 for a shared synthetic demo. Demo messages are visible to other visitors. Use fictional data. The public demo never contacts the TMS. For actual sandbox operations set the environment variables below before starting. Switch to ops, sign in, sync, then open a shipment's customer chat link in a separate window. Distribute only to the intended customer. Anyone holding that link can speak as that customer. Ops responses are limited to approved multilingual templates.

## Deployment

Deploy the repository root with Vercel using the Other preset. Attach a private Blob store or configure pooled PostgreSQL with TLS. Blob serializes writes per scope and is for low-volume pilots. Prefer PostgreSQL for concurrent tenants. Run one deployment per database. Tables are created on first use. Production requires persistent storage and a stable encryption secret.

| Variable | Purpose |
|---|---|
| DATABASE_URL | PostgreSQL connection URI. If omitted locally, DB_FILE defaults to /tmp/reattempt.db. |
| APP_SECRET | Random 32-byte or longer secret, kept stable to decrypt sessions. Back up securely. |
| ENABLE_EVAL | Set to 1 for the assessment. Evaluation tenants are isolated from the desk. |
| OPS_TOKEN | Strong random password for the private desk. |
| TMS_API_KEY | Desk tenant key from POST /v1/sandbox/tenants. |
| CRON_SECRET | Bearer token shared with scheduled polling. |
| REMINDER_SECONDS | Defaults to 1800. One reminder then one more interval before handoff. |
| BRAND_CONFIG | Optional JSON object containing per-brand settings. |

Example brand configuration

```json
{"Example":{"greeting":{"en":"Hello from","hi":"नमस्ते"},"languages":["en","hi"],"actions":["address_update","reattempt","rto"]}}
```

To enable the ten-minute poll, set the GitHub Actions variable PILOT_URL to the public origin without trailing slash and the repository secret CRON_SECRET to the same value as on Vercel. Run the workflow manually for the first sync. Scheduled jobs may run late. The authenticated GET /api/cron sweeps open cases and paginates up to 100 pages. Manual sync also works. Budget at least two minutes for an initial 2,000 record import. A timeout can be retried safely. The TMS is limited to 30 requests per key per rolling minute across processes using the database ledger. Retries use exponential backoff and jitter, respect Retry-After and reuse a stable operation key.

## Evaluation

- POST /api/eval/conversations with JSON fields awb and tms_api_key returns conversation_id and messages.
- POST /api/eval/conversations/{id}/messages with field text waits for confirmed writes and returns messages. A failed upstream call can return 503. Pending requests keep their operation key for retry.
- Run `python evaluate.py /path/to/sample_conversations.jsonl` with the original pilot pack kept outside the repository. The provided 300 cases matched 300 expected actions and supplied structured fields in local replay. Replay fixes the reference date to a Monday and assumes valid six-digit PINs are served. It does not score response wording, actual delivery, hidden cases or real network failures. Separate unit tests cover reminder timing, Sunday rejection, duplicate protection, takeover boundaries and invalid service areas.

## Operations and limitations

An encrypted case stores the conversation, tenant credential, proposal and event history. Access logs are suppressed by the app. No raw phone numbers are imported. Restrict platform logs and purge pilot data after evaluation. Do not use real credentials or customer data in this sandbox. Turn off evaluation after grading.

An accepted payment-mode change means payment pending. A confirmed re-attempt still needs delivery verification. The dashboard measures time from ingestion and estimates cost at ₹0.25 per outbound message. No real WhatsApp gateway, voice calling, production identity verification or real billing data. Date parsing supports relative dates, weekdays and ISO dates. Prefer unambiguous day and slot pairs. Multi-action requests and uncommon wording need desk review.

Read [discovery](docs/discovery.md) and [walkthrough and submission text](docs/walkthrough.md).
