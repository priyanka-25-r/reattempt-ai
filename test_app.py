import tempfile, unittest, os, json
from unittest.mock import patch
from api import index as app
from agent import turn


class Flow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        p = patch.dict(
            os.environ,
            DB_FILE=self.temp.name + "/test.db",
            ENABLE_EVAL="1",
            TMS_API_KEY="fake",
        )
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(app, "pg", None)
        p.start()
        self.addCleanup(p.stop)
        app.setup()
        self.e = dict(
            awb="AWB1",
            ndr_id="N1",
            reason_code="ADDRESS_ISSUE",
            brand="Sample",
            address={"city": "Delhi"},
            customer={},
        )
        self.c = app.add(self.e, "fake", "ops")

    def msg(self, t):
        return app.process(self.c["id"], "ops", "message", t)

    def state(self):
        return app.rows("ops")[0]

    def test_response_loss(self):
        seen = set()
        tries = []

        def send(req, timeout):
            seen.add(req.get_header("Idempotency-key"))
            tries.append(1)
            if len(tries) == 1:
                raise TimeoutError()
            from io import BytesIO

            return BytesIO(b"{}")

        with patch.object(app.http, "urlopen", send), patch.object(app.time, "sleep"):
            self.msg("Cancel")
            self.assertFalse(tries)
            self.msg("Yes")
            self.msg("Yes")
            self.assertEqual((len(seen), len(tries)), (1, 2))
            self.assertNotIn(None, seen)

    def test_remind(self):
        with patch.dict(os.environ, REMINDER_SECONDS="0"):
            for _ in range(3):
                app.process(self.c["id"], "ops", "tick")
            self.assertEqual(self.state()["status"], "Human")
            self.assertEqual(
                len([e for e in self.state()["events"] if e["role"] == "Agent"]), 2
            )

    def test_stop(self):
        with patch.object(app, "tms") as t:
            self.msg("STOP")
            self.assertEqual(self.msg("Please deliver"), [])
            self.assertEqual(t.call_count, 1)

    def test_customer(self):
        r = app.dispatch("/api/chat", {}, "Bearer " + self.c["id"], "GET")[0]
        self.assertNotIn("key", r)
        self.assertNotIn("ndr", r)

    def test_pin(self):
        with patch.object(app, "tms", return_value={"serviceable": False}) as t:
            self.msg("Flat 302, near park, 600002")
            self.msg("Yes")
            self.assertEqual(t.call_count, 1)
            self.assertNotIn("write", self.state())

    def test_date(self):
        turn(self.c, "tomorrow morning", None, app.dt.date(2026, 12, 26))
        self.assertNotIn("proposal", self.c)

    def test_pages(self):
        with patch.object(
            app,
            "tms",
            side_effect=[
                {"data": [self.e], "next_page": 2},
                {"data": [self.e], "next_page": None},
            ],
        ) as t:
            app.poll(1, 5)
            self.assertEqual(t.call_count, 2)
            self.assertEqual(len(app.rows("ops")), 1)

    def test_eval(self):
        u = "/api/eval/conversations"
        with patch.object(app, "tms", return_value={"data": [self.e]}) as t:
            x = app.dispatch(u, dict(awb="AWB1", tms_api_key="test"), "", "POST")
            for msg in ["Online pay karna hai", "Haan"]:
                r = app.dispatch(
                    u + "/" + x["conversation_id"] + "/messages",
                    {"text": msg},
                    "",
                    "POST",
                )
                self.assertIn("text", r["messages"][0])
            self.assertEqual(t.call_args.args[1], "shipments/AWB1/payment-mode")
