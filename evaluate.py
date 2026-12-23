from agent import *
import sys, json, collections

total = ok = 0
fail = collections.Counter()
for l in open(sys.argv[1]):
    x = json.loads(l)
    c = start(
        dict(
            awb="fixture",
            brand=x["brand"],
            reason_code=x["reason_code"],
            address=dict(city=x["city"]),
            customer=dict(preferred_language=x["language"]),
        )
    )
    for t in x["customer_turns"]:
        turn(c, t, lambda pin: True, dt.date(2026, 12, 21))
    g = x["gold"].copy()
    if "day_offset" in g:
        g["date"] = str(dt.date(2026, 12, 21) + dt.timedelta(days=g.pop("day_offset")))
    if "must_reject_pincode" in g:
        g["rejected"] = g.pop("must_reject_pincode")
    g.pop("expected_behaviour", None)
    result = {**c, **c.get("write", {})}
    total += 1
    errors = tuple(k for k, v in g.items() if result.get(k) != v)
    if errors:
        fail[errors] += 1
    else:
        ok += 1
print(ok, total, fail)
