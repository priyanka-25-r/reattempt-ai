import http.client as client
from agent import *
import os, time, sqlite3, json, hashlib, urllib.request as http, urllib.error, random, secrets, contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from cryptography.fernet import Fernet
from pathlib import Path
import base64

env = os.environ.get
pg = env("DATABASE_URL")
blob = bool(not pg and env("BLOB_READ_WRITE_TOKEN"))
if blob:
    from snapshot import active, snapshot


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def local_secret():
    path = Path(env("DB_FILE", "/tmp/reattempt.db") + ".secret")
    try:
        with path.open("x") as out:
            path.chmod(0o600)
            out.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text()


secret = env("APP_SECRET") or local_secret()
cipher = Fernet(base64.urlsafe_b64encode(bytes.fromhex(digest(secret))))


@contextlib.contextmanager
def db():
    if blob:
        con = active.get()
    elif pg:
        import psycopg

        con = psycopg.connect(pg)
    else:
        con = sqlite3.connect(env("DB_FILE", "/tmp/reattempt.db"), timeout=60)
    try:
        if not pg:
            con.execute("BEGIN IMMEDIATE")

        def q(sql, *params):
            return con.execute(sql.replace("?", "%s") if pg else sql, params)

        yield q
        con.commit()
    except:
        con.rollback()
        raise
    finally:
        if not blob:
            con.close()


def setup():
    if env("VERCEL") and ((not pg and not blob) or not env("APP_SECRET")):
        raise Failure(503)
    with db() as q:
        q(
            "CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, scope TEXT, payload TEXT)"
        )
        q("CREATE TABLE IF NOT EXISTS limits(id TEXT PRIMARY KEY, ticks TEXT)")


class Failure(Exception):
    pass


def limit(key):
    while True:
        with db() as q:
            k = digest(key)
            q("INSERT INTO limits VALUES(?,'[]') ON CONFLICT DO NOTHING", k)
            now = time.time()
            ticks = [
                t
                for t in json.loads(
                    q(
                        "SELECT ticks FROM limits WHERE id=?"
                        + (" FOR UPDATE" if pg else ""),
                        k,
                    ).fetchone()[0]
                )
                if t > now - 60
            ]
            if len(ticks) < 30:
                q("UPDATE limits SET ticks=? WHERE id=?", json.dumps(ticks + [now]), k)
                return
        time.sleep(max(0.05, ticks[0] + 60 - now))


def tms(key, path, body=None, idem=None):
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if idem:
        headers["Idempotency-Key"] = idem
    req = http.Request(
        "https://d2fx6o52qv8n2b.cloudfront.net/v1/" + path,
        None if body is None else json.dumps(body).encode(),
        headers,
    )
    for i in range(5):
        limit(key)
        delay = 0.4 * 2**i + random.random() * 0.3
        try:
            with http.urlopen(req, timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                delay = float(e.headers.get("Retry-After", 60))
            elif e.code < 500:
                raise Failure(e.code)
        except (OSError, ValueError, client.IncompleteRead):
            pass
        if i < 4:
            time.sleep(delay)
    raise Failure(503)


def event(c, role, text):
    if text:
        c["events"].append(dict(role=role, text=text, at=time.time()))


def encode(c):
    return cipher.encrypt(json.dumps(c).encode()).decode()


def decode(x):
    return json.loads(cipher.decrypt(x.encode()))


def build(e, key, scope):
    cid = digest(secret + key + e["ndr_id"] + scope)
    c = start(e)
    c.update(
        id=cid,
        key=key,
        scope=scope,
        ndr=e["ndr_id"],
        created=time.time(),
        attempt=e.get("attempted_at"),
    )
    event(c, "System", "NDR received · " + c["reason"])
    event(c, "Agent", opening(c))
    return c


def add(e, key, scope):
    c = build(e, key, scope)
    cid = c["id"]
    with db() as q:
        q(
            "INSERT INTO cases VALUES(?,?,?) ON CONFLICT DO NOTHING",
            cid,
            scope,
            encode(c),
        )
        return decode(q("SELECT payload FROM cases WHERE id=?", cid).fetchone()[0])


def rows(scope):
    with db() as q:
        return [
            decode(x[0]) for x in q("SELECT payload FROM cases WHERE scope=?", scope)
        ]


def poll(page=1, count=1):
    key = env("TMS_API_KEY")
    if not key:
        raise Failure(400)
    for _ in range(count):
        data = tms(key, f"ndr?status=open&page={page}&per_page=50")
        cases = [build(e, key, "ops") for e in data["data"]]
        if cases:
            values = ",".join(["(?,?,?)"] * len(cases))
            with db() as q:
                q(
                    "INSERT INTO cases VALUES " + values + " ON CONFLICT DO NOTHING",
                    *[v for c in cases for v in (c["id"], "ops", encode(c))],
                )
        page = data["next_page"]
        if not page:
            break
    return page


def tick(c):
    if c["status"] != "Open" or any(x["role"] == "Customer" for x in c["events"]):
        return
    if time.time() - c["events"][-1]["at"] < int(env("REMINDER_SECONDS", "1800")):
        return
    if c.get("reminded"):
        c.update(status="Human")
        event(c, "System", "No response · assigned to desk")
    else:
        c["reminded"] = True
        event(c, "Agent", say(c, "remind") + " " + ask(c))


def locked(q, cid, scope):
    r = q(
        "SELECT payload FROM cases WHERE id=? AND scope=?"
        + (" FOR UPDATE" if pg else ""),
        cid,
        scope,
    ).fetchone()
    if not r:
        raise Failure(404)
    return decode(r[0])


def save(q, c):
    q("UPDATE cases SET payload=? WHERE id=?", encode(c), c["id"])


def process(cid, scope, op, text=""):
    # Validate remotely outside a SQLite transaction to keep the quota ledger independent.
    with db() as q:
        c = locked(q, cid, scope)
    pin = re.search(r"(?<!\d)[1-9]\d{5}(?!\d)", text)
    valid = True
    if (
        pin
        and c["key"]
        and c["status"] == "Open"
        and op == "message"
        and not text.lower().startswith("stop")
    ):
        valid = tms(c["key"], "pincodes/" + pin[0]).get("serviceable", False)
    replies = []
    with db() as q:
        c = locked(q, cid, scope)
        if c["status"] == "Opted out":
            return []
        if op == "tick":
            tick(c)
        elif op == "take" and c["status"] in ["Human", "Open"]:
            c["status"] = "Open" if c["status"] == "Human" else "Human"
            c.pop("proposal", None)
            event(
                c,
                "System",
                "Assigned to " + ("desk" if c["status"] == "Human" else "agent"),
            )
        elif op == "desk" and c["status"] == "Human":
            if text not in ["want", "address", "when", "pay", "human"]:
                raise Failure(400)
            event(c, "Desk", say(c, text))
        elif op == "message" and (
            c["status"] != "Pending" or text.strip().lower() == "stop"
        ):
            event(c, "Customer", text)
            reply = turn(c, text, lambda x: valid)
            if c["status"] == "Pending":
                if reply:
                    c["reply"] = reply
                    event(c, "System", "Submitting " + c["action"])
            elif reply:
                event(c, "Agent", reply)
                replies.append(reply)
        save(q, c)
    if c["status"] == "Pending":
        a = c["action"]
        b = c["write"]
        token = digest(c["ndr"] + a + json.dumps(b, sort_keys=True))
        try:
            if c["key"]:
                tms(c["key"], "shipments/" + c["awb"] + "/" + PATH[a], b, token)
            error = None
        except Failure as ex:
            error = ex.args[0]
        with db() as q:
            c = locked(q, cid, scope)
            if c["status"] == "Pending" and c["action"] == a:
                if error:
                    event(
                        c,
                        "System",
                        (
                            "TMS unavailable · retry queued"
                            if error >= 500
                            else "TMS rejected · desk review"
                        ),
                    )
                    if error < 500 and a != "opt_out":
                        c["status"] = "Human"
                else:
                    c.update(
                        status=(
                            "Opted out"
                            if a == "opt_out"
                            else "Returned" if a == "rto" else "Rescued"
                        ),
                        finished=time.time(),
                    )
                    event(
                        c,
                        "System",
                        ("TMS" if c["key"] else "Simulation")
                        + " accepted · "
                        + PATH[a],
                    )
                    event(c, "Agent", c["reply"])
                    replies.append(c["reply"])
                save(q, c)
        if error:
            raise Failure(503 if error >= 500 else 422)
    return [{"text": r} for r in replies]


def demo():
    for i, (brand, reason, lang) in enumerate(
        [
            ("Wakefit", "CUSTOMER_NOT_REACHABLE", "en"),
            ("Plum", "ADDRESS_ISSUE", "en"),
            ("boAt", "COD_NOT_READY", "ta"),
            ("Bewakoof", "CUSTOMER_REFUSED", "hi"),
            ("Noise", "FUTURE_DELIVERY_REQUESTED", "en"),
            ("Mamaearth", "COD_NOT_READY", "en"),
            ("Lenskart", "CUSTOMER_REFUSED", "en"),
            ("Sugar", "ADDRESS_ISSUE", "en"),
        ]
    ):
        c = add(
            dict(
                awb="DEMO" + str(48120 + i),
                ndr_id=str(i),
                brand=brand,
                reason_code=reason,
                address={"city": "Chennai"},
                customer={"preferred_language": lang},
            ),
            "",
            "demo",
        )
        if len(c["events"]) == 2:
            for msg in {
                4: ["Tomorrow evening", "Yes"],
                5: ["Pay online", "Yes"],
                6: ["Cancel", "Yes"],
                7: ["human"],
            }.get(i, []):
                process(c["id"], "demo", "message", msg)


def dispatch(path, b, auth, method):
    if not blob:
        return route(path, b, auth, method)
    if path == "/api/cron":
        if not env("CRON_SECRET") or not secrets.compare_digest(
            auth, "Bearer " + env("CRON_SECRET")
        ):
            raise Failure(403)
        for scope in ["eval", "ops"]:
            with snapshot(scope, True):
                result = route(path, b, auth, method, scope)
        return result
    scope = (
        "eval"
        if path.startswith("/api/eval/")
        else "demo" if path == "/api/demo" else "ops"
    )
    try:
        with snapshot(scope, method == "POST") as con:
            return route(path, b, auth, method)
    except Failure:
        raise
    except Exception as ex:
        print("Storage error", type(ex).__name__)
        raise Failure(503)


def route(path, b, auth, method, only=None):
    setup()
    if path == "/api/cron":
        if not env("CRON_SECRET") or not secrets.compare_digest(
            auth, "Bearer " + env("CRON_SECRET")
        ):
            raise Failure(403)
        for scope in ([only] if only else ("ops", "eval")):
            due = []
            for c in rows(scope):
                if c["status"] == "Pending":
                    try:
                        process(c["id"], scope, "tick")
                    except Failure:
                        continue
                elif c["status"] == "Open" and time.time() - c["events"][-1][
                    "at"
                ] >= int(env("REMINDER_SECONDS", "1800")):
                    due.append(c["id"])
            for start_at in range(0, len(due), 100):
                ids = due[start_at : start_at + 100]
                with db() as q:
                    changed = []
                    for row in q(
                        "SELECT payload FROM cases WHERE id IN ("
                        + ",".join("?" for _ in ids)
                        + ")"
                        + (" FOR UPDATE" if pg else ""),
                        *ids,
                    ):
                        c = decode(row[0])
                        before = len(c["events"])
                        tick(c)
                        if len(c["events"]) != before:
                            changed.append((c["id"], encode(c)))
                    if changed:
                        q(
                            "UPDATE cases SET payload=CASE id "
                            + " ".join(["WHEN ? THEN ?"] * len(changed))
                            + " ELSE payload END WHERE id IN ("
                            + ",".join("?" for _ in changed)
                            + ")",
                            *[x for pair in changed for x in pair],
                            *[pair[0] for pair in changed],
                        )
        return {"next": poll(1, 100) if only != "eval" and env("TMS_API_KEY") else None}
    if (
        path.startswith("/api/eval/conversations")
        and env("ENABLE_EVAL") == "1"
        and method == "POST"
    ):
        if path == "/api/eval/conversations":
            awb = b["awb"]
            key = b["tms_api_key"]
            if not re.fullmatch("[A-Za-z0-9_-]{1,80}", awb) or not re.fullmatch(
                "[!-~]{1,256}", key
            ):
                raise Failure(400)
            data = tms(key, "ndr?awb=" + awb)["data"]
            e = next(
                (
                    e
                    for e in data
                    if e["awb"] == awb and e.get("status", "open") == "open"
                ),
                None,
            )
            if not e:
                raise Failure(404)
            c = add(e, key, "eval")
            return dict(
                conversation_id=c["id"],
                messages=(
                    []
                    if c.get("action") == "opt_out"
                    else [dict(text=c["events"][1]["text"])]
                ),
            )
        if re.fullmatch("/api/eval/conversations/[a-f0-9]{64}/messages", path):
            return dict(
                messages=process(path.split("/")[-2], "eval", "message", b["text"])
            )
    if path == "/api/chat":
        cid = auth.removeprefix("Bearer ")
        if not re.fullmatch("[a-f0-9]{64}", cid):
            raise Failure(403)
        if method == "POST":
            process(cid, "ops", "message", b["text"])
        with db() as q:
            c = locked(q, cid, "ops")
        return [
            dict(
                id=cid,
                status=c["status"],
                awb=c["awb"][-4:],
                reason="",
                brand=c["brand"],
                lang=c["lang"],
                city="",
                events=[e for e in c["events"] if e["role"] != "System"],
            )
        ]
    if path not in ("/api/demo", "/api/ops"):
        raise Failure(404)
    scope = path[5:]
    if scope == "ops" and (
        not env("OPS_TOKEN")
        or not secrets.compare_digest(auth, "Bearer " + env("OPS_TOKEN"))
    ):
        raise Failure(403)
    if scope == "demo" and not rows(scope):
        demo()
    if method == "POST":
        if b.get("op") not in ("message", "take", "sync", "desk"):
            raise Failure(400)
        if b["op"] == "message" and scope == "ops":
            raise Failure(403)
        if b["op"] == "sync" and scope == "ops":
            return {"next": poll(int(b.get("page", 1)))}
        process(b["id"], scope, b["op"], b.get("text", ""))
    data = rows(scope)
    for c in data:
        c.pop("key")
        c.pop("reply", None)
    return sorted(data, key=lambda c: c["created"], reverse=scope == "ops")


class handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/index":
            from urllib.parse import parse_qs, urlsplit

            path = "/api/" + parse_qs(urlsplit(self.path).query).get("path", [""])[-1]
        code = 200
        mime = "application/json"
        try:
            if path == "/":
                body = Path("public/index.html").read_bytes()
                mime = "text/html; charset=utf-8"
            else:
                n = int(self.headers.get("Content-Length", 0))
                if n > 4096:
                    raise Failure(413)
                b = json.loads(self.rfile.read(n)) if n else {}
                if not isinstance(b, dict) or not isinstance(b.get("text", ""), str):
                    raise Failure(400)
                body = json.dumps(
                    dispatch(
                        path, b, self.headers.get("Authorization", ""), self.command
                    )
                ).encode()
        except Failure as ex:
            code = ex.args[0]
            body = b'{"error":"Request failed"}'
        except (KeyError, TypeError, ValueError):
            code = 400
            body = b"{}"
        except Exception:
            code = 500
            body = b"{}"
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()
