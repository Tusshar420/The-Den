import base64
import json
import socket
import threading
import time
import unittest

import license as engine
from tests.helpers import ServerTest, throwaway_key

MACHINE_A = "a" * 32
MACHINE_B = "b" * 32


class CheckinTest(ServerTest):
    def check(self, token, machine=MACHINE_A, version="2.1.0", ip="10.20.0.1"):
        return self.client.post("/den-license/v1/check", {"token": token, "machine": machine, "version": version}, ip=ip)

    def test_valid_and_first_machine_wins(self):
        token = self.new_user()["token"]
        r = self.check(token)
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json(), {"valid": True, "revoked": False, "tools": "*", "name": "Priya Shah",
                                  "modules": "*", "updates": {"mode": "all", "upto": ""}})
        r = self.check(token, MACHINE_B)
        self.assertEqual(r.json(), {"valid": False, "reason": "machine", "name": "Priya Shah"})
        self.assertTrue(self.check(token, MACHINE_A).json()["valid"])
        rec = next(iter(self.app.state.licensing.records().values()))
        self.assertEqual(rec["machine_id"], MACHINE_A)
        self.assertEqual(rec["last_ip"], "")              # no IP is ever saved
        self.assertEqual(rec["last_version"], "2.1.0")

    def test_revoked(self):
        token = self.new_user()["token"]
        lic_id = engine.read_token(token)["id"]
        self.app.state.licensing.revoke(lic_id, True)
        self.assertEqual(self.check(token).json(), {"valid": False, "reason": "revoked", "name": "Priya Shah"})

    def test_unknown_licence(self):
        # Signed by our key, but never handed out by this server.
        token = self.app.state.licensing.manager.create("Ghost")[1]
        self.app.state.licensing.remove(engine.read_token(token)["id"])
        r = self.check(token)
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json(), {"valid": False, "reason": "unknown"})

    def test_bad_requests(self):
        token = self.new_user()["token"]
        other_key = engine.Ed25519PrivateKey.from_private_bytes(bytes.fromhex(throwaway_key()))
        data = engine.read_token(token)
        forged = engine.make_token(other_key, data)                     # same fields, wrong key
        tampered = dict(data, name="Someone Else")
        tampered_token = base64.urlsafe_b64encode(json.dumps(tampered).encode()).decode()
        bodies = [
            {"token": forged, "machine": MACHINE_A, "version": "1"},
            {"token": tampered_token, "machine": MACHINE_A, "version": "1"},
            {"token": "garbage", "machine": MACHINE_A, "version": "1"},
            {"token": token, "machine": "", "version": "1"},
            {"token": token, "machine": "m" * 65, "version": "1"},
            {"token": token, "machine": MACHINE_A},
            {"token": token, "machine": MACHINE_A, "version": "1", "extra": 1},
            {"token": token, "machine": 5, "version": "1"},
        ]
        for b in bodies:
            r = self.client.post("/den-license/v1/check", b, ip="10.21.0.1")
            self.assertEqual(r.status, 400, b)
            self.assertEqual(r.json(), {"valid": False, "reason": "bad_request"})
        r = self.client.post("/den-license/v1/check", raw=b"{oops", ip="10.21.0.2")
        self.assertEqual(r.status, 400)

    def test_rate_limit_after_30_bad_requests(self):
        token = self.new_user()["token"]
        for _ in range(30):
            self.assertEqual(self.check("junk", ip="10.22.0.1").status, 400)
        r = self.check(token, ip="10.22.0.1")
        self.assertEqual(r.status, 429)
        self.assertEqual(r.json(), {"valid": False, "reason": "rate_limited"})
        self.assertEqual(self.check(token, ip="10.22.0.2").status, 200)

    def test_reset_computer_lets_a_new_machine_in(self):
        token = self.new_user()["token"]
        self.check(token, MACHINE_A)
        self.assertEqual(self.check(token, MACHINE_B).json()["reason"], "machine")
        self.app.state.licensing.reset_computer(engine.read_token(token)["id"])
        self.assertTrue(self.check(token, MACHINE_B).json()["valid"])
        self.assertEqual(self.check(token, MACHINE_A).json()["reason"], "machine")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class RealDenClientTest(ServerTest):
    """The Den's own licence client (license.CheckinClient), over real HTTP, end to end."""

    def setUp(self):
        import uvicorn
        self.port = _free_port()
        self.env = {"DEN_PUBLIC_URL": f"http://127.0.0.1:{self.port}"}
        super().setUp()
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port,
                                                    log_level="warning", access_log=False))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        deadline = time.time() + 10
        while not self.server.started and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(self.server.started, "server didn't start")

    def tearDown(self):
        self.server.should_exit = True
        self.thread.join(timeout=10)
        super().tearDown()

    def test_signup_install_checkin(self):
        lic = self.new_user()
        store: dict = {}
        client = engine.CheckinClient(lambda k, d=None: store.get(k, d), store.__setitem__)
        # The Den uses the public key baked into its install - here, the server's real one.
        state = client.install(lic["token"], self.app.state.licensing.public_key, lic["server_url"])
        self.assertEqual(state["status"], "ok")
        state = client.checkin("2.1.0")
        self.assertEqual(state["status"], "ok")
        self.assertIsNotNone(state["last_checkin"])

        self.app.state.licensing.revoke(engine.read_token(lic["token"])["id"], True)
        self.assertEqual(client.checkin("2.1.0")["status"], "locked")


if __name__ == "__main__":
    unittest.main()
