# ReAttempt AI architecture

ReAttempt helps a delivery desk resolve non-delivery reports (NDRs) for cash-on-delivery shipments. The transport management system (TMS) owns shipment status. ReAttempt stores the conversation, proposed changes and a timeline of actions for each case.

## System overview

```mermaid
flowchart TD
    A[Scheduled poll or manual sync] --> B[Python API]
    B -->|Read open NDRs| C[TMS sandbox]
    C -->|Paginated events| B
    B <--> D[(Encrypted case records)]
    E[Customer web chat] <-->|Messages| B
    B <--> F[Multilingual rules engine]
    B -->|Confirmed change or opt-out| C
    G[Operations desk] <-->|Review and takeover| B
```

| Component | Responsibility |
| --- | --- |
| [Web client](public/index.html) | Customer chat, shipment queue, desk replies, timeline, analytics and CSV export |
| [API and orchestrator](api/index.py) | Access checks, polling, state transitions, serviceability checks, TMS writes and retries |
| [Conversation engine](agent.py) | Recognise language and intent, extract fields, validate dates and ask for confirmation |
| [Snapshot storage](snapshot.py) | Load and save versioned SQLite snapshots in private Vercel Blob |
| [Scheduled workflow](.github/workflows/pilot.yml) | Run tests on push and request polling and reminder checks every ten minutes when configured |

## From failed delivery to confirmed action

1. The API requests open NDRs in pages of 50 and follows the next-page pointer. It derives a case ID from the application secret, tenant key, NDR ID and workspace. Repeated polls preserve existing cases.
2. The agent chooses an opening question from the failure reason and preferred language. The desk can open a customer-specific chat link. The pilot does not send WhatsApp messages or place calls.
3. The agent interprets English, Hinglish, Hindi or Tamil locally using rules and templates. It asks for missing details, reads back a proposed action and waits for explicit confirmation. A correction replaces the proposal.
4. The API records the pending action, sends it to the TMS and records the response. The customer receives a success message after the TMS accepts the change.
5. The desk can inspect the timeline, pause automation, send approved replies and resume the agent.

| Customer intent | Validation and TMS action |
| --- | --- |
| Retry delivery | Use an IST date from today through three days ahead, excluding Sunday. Confirm morning, afternoon or evening before sending `reattempt`. |
| Correct address | Collect house and street, landmark and six-digit PIN. Check serviceability in the sandbox and retain the shipment city for `address`. |
| Pay online | Confirm the switch and send `payment-mode`. The TMS handles the payment link. Payment can still be pending. |
| Return to origin | Confirm the customer wants to return the order before sending `rto`. |
| STOP | Call `opt-out` without a second confirmation. After acknowledgement, suppress further replies. |

For example, if the customer requests tomorrow evening and then says “Actually morning”, the agent presents the revised morning slot. Only a subsequent confirmation authorises the write.

## Failure handling and escalation

- **Lost response.** Each write carries an `Idempotency-Key` derived from the NDR ID, action and consistently ordered JSON payload. A retry sends the same key so the sandbox can recognise a previously accepted booking. This depends on TMS deduplication.
- **Transient failures.** The client tracks a rolling 30-request budget per key within its storage scope. It honours `Retry-After` for rate limits and uses exponential backoff with jitter for transient failures. A scheduled sweep retries persisted pending actions.
- **Ambiguity.** Two failed clarification attempts route the case to the desk. A wrong-number report or request for a human can trigger immediate handoff. Abuse ends the conversation politely. Templates avoid refund, discount and free-delivery promises.
- **Silence.** After 30 minutes by default, the next scheduled sweep sends one reminder. After another interval without a customer reply, the desk receives the case. Actual timing depends on the scheduler.

## API boundaries and privacy

| Route | Use and access |
| --- | --- |
| `/api/demo` | Shared synthetic conversations with simulated writes. Use fictional data. |
| `/api/ops` | Private desk protected by the operations bearer token |
| `/api/chat` | Customer access scoped to one case using the private link token |
| `/api/cron` | Polling and reminder sweep authenticated with the scheduler secret |
| `POST /api/eval/conversations` | With `ENABLE_EVAL=1`, accept `awb` and `tms_api_key`, then return a conversation ID and opening messages |
| `POST /api/eval/conversations/{id}/messages` | Accept `text` and return replies after processing any required write |

The application encrypts stored case payloads with Fernet using a key derived from `APP_SECRET`. Keep the secret stable across deployments. The app suppresses request logging and sends no customer data to an external language model. Customer links grant access to a conversation and must remain private.

## Deployment and limits

Vercel serves the web client and Python API. The pilot uses private Blob snapshots with separate demo, ops and evaluation scopes. Each scope serialises writes using a lease. Snapshot changes become durable when the snapshot is saved. Interruption before that point can lose local progress. PostgreSQL is supported through `DATABASE_URL` and is preferable for concurrent workloads. Local development defaults to SQLite.

Analytics distinguish accepted recovery actions from final deliveries. Rescue rate divides accepted recovery cases by contacted cases. The cost estimate assumes ₹0.25 per outbound chat message. Actual RTO reduction requires final delivery data and a comparison cohort.

## Verification

Run `python -m unittest` for [regression tests](test_app.py). Run `python evaluate.py /path/to/sample_conversations.jsonl` to [replay the pilot cases](evaluate.py). Replay uses a fixed Monday and simulated serviceability. Verify actual writes separately by reading the sandbox shipment timeline.

See the [setup guide](README.md), [discovery note](docs/discovery.md) and [walkthrough](docs/walkthrough.md).
