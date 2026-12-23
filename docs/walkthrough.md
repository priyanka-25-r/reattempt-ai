# Five-minute walkthrough

1. Open the demo. Choose a missed delivery and send “Kal shaam”. Read back the date, then confirm with “Haan”. If tomorrow is Sunday, choose another date.
2. Open an address case. Send “Flat 4, Rose Road, near Metro, 60002”, then “600020”. Confirm after checking the summary. Demo validates format only. Ops and evaluation check sandbox serviceability.
3. Take over another conversation. Choose an approved desk reply and resume automation. Show the timeline and try STOP. Explain the difference between a provisional recovery and a delivered parcel.
4. Run the tests. The timeout test simulates the remote system accepting a write while the first response is lost.

## If Ritu reports a wrong reschedule

“I’m sorry we sent the courier to the wrong slot. I’ll pause automatic changes for this shipment and have the desk check the active run before anyone sends another request. I’ll compare the customer’s confirmation, IST date, request key and TMS timeline. We’ll contact the customer through an allowed channel to agree the right slot and coordinate one correction with dispatch. I’ll check other shipments for the same pattern, add a regression test and report the affected count and fix before resuming.”

## Trade-offs

Local language rules keep addresses and phone numbers away from external models. They miss uncommon paraphrases. Review failures weekly and test unseen wording before extending coverage. Polling covers dropped webhooks but takes quota. Start with a small brand cohort. A staffed exception queue has priority over voice.

## Submission copy

ReAttempt helps COD customers correct an address, arrange another delivery, switch to prepaid or confirm a return in four languages.
A Python rules engine connects web chat and an ops console to the TMS with confirmed, idempotent writes and serviceability checks.
Next I would measure verified deliveries against a holdout and add consent-based voice follow-up.
