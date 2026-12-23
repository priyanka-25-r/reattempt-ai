# Dellivery | NDR pilot decision note

## People and workflow

A COD customer misses the first visit. The courier records an NDR in the TMS. Forty Gurugram agents work from a spreadsheet and phone customers, reaching about 35%. Delay leaves little time before the shipment is returned. Each RTO costs the brand ₹150–200. The desk lead needs an exception queue, couriers need a single correct instruction, and the brand needs evidence that deliveries improve.

## Pilot boundary

Poll open NDRs, deduplicate by tenant and event, open a multilingual web conversation, collect one correction and read it back. Only explicit confirmation authorises a change. Check serviceability before accepting an address. Ask the customer to verify a disputed order before confirming return. Only the TMS initiates prepaid payment. One reminder after 30 minutes of silence, then desk review after another 30. STOP takes priority, including during takeover. Abuse ends the chat politely.

Pilot uses a web inbox. Generating an opening message measures readiness. Actual reach requires link distribution and customer interaction. No production WhatsApp, voice calls, money collection, refunds, pricing changes, automated courier dispatch or guaranteed delivery. Exclude closed shipments. Desk agents can use approved responses and return control to automation.

## Measurement

Track distinct shipments by first failure cohort. Keep attempted orders and NDRs as separate denominators. Confirm the historical RTO denominator with Ritu before comparing against 31%. The reported 18% is first-attempt failure across COD orders.

| Four-week measure | Definition and target |
|---|---|
| Outreach | Share of eligible NDRs with first outbound within 30 minutes, target 100%. Track replies separately against 35% phone reach. |
| RTO | Final returns / eligible mature NDRs, pilot working denominator. Target below 24% from 31%. |
| Retry success | Delivered on next attempt / completed re-attempts, above 70%. |
| Resolution | Median elapsed time from NDR to confirmed outcome under two hours. Track still-open age and p90. |
| Economics | Channel, compute and desk spend / verified recovered deliveries. Review above ₹10. |

Console metrics start at ingestion. Accepted changes are provisional rescues. Join final TMS delivery records before reporting real savings. Run a matched holdout by brand, reason and region with normal calls. Compare delivered share and RTO after equal observation windows.

## Risks and first week

Start with two brands and a staffed shift. Review ambiguous messages with native speakers daily. Audit duplicate writes, Sunday requests, rejected PINs, stale events, opt-outs, unresolved backlog and polling lag. Pause automated writes after any confirmed double booking or contact after STOP. Quota is shared by reads and writes. A lost response must reuse the original idempotency key. Restrict access to customer links, rotate secrets and agree on data retention before production.
