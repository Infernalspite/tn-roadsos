import tempfile
import unittest
from pathlib import Path

from firstdoor import auth, store


class Logins(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000.0
        self.store = store.Store(":memory:")
        self.auth = auth.Auth(self.store, clock=lambda: self.now)
        self.auth.create("asha", "correct-horse", "state")

    def test_a_right_password_opens_a_session(self):
        token = self.auth.login("asha", "correct-horse", "1.1.1.1")
        self.assertEqual(self.auth.session(token)["role"], "state")

    def test_the_password_is_not_stored(self):
        row = self.store.user("asha")
        self.assertNotIn(b"correct-horse", row["hash"] + row["salt"])

    def test_a_wrong_password_or_unknown_name_says_the_same(self):
        for name, password in (("asha", "wrong-password"), ("nobody", "correct-horse")):
            with self.assertRaisesRegex(auth.AuthError, "name or password"):
                self.auth.login(name, password, "1.1.1.1")

    def test_guessing_is_stopped_for_a_while(self):
        for _ in range(5):
            with self.assertRaises(auth.AuthError):
                self.auth.login("asha", "wrong-password", "2.2.2.2")
        with self.assertRaisesRegex(auth.AuthError, "Too many"):
            self.auth.login("asha", "correct-horse", "2.2.2.2")
        self.now += 301
        self.assertTrue(self.auth.login("asha", "correct-horse", "2.2.2.2"))

    def test_sessions_end(self):
        token = self.auth.login("asha", "correct-horse", "1.1.1.1")
        self.auth.logout(token)
        self.assertIsNone(self.auth.session(token))
        token = self.auth.login("asha", "correct-horse", "1.1.1.1")
        self.now += auth.SESSION_SECONDS + 1
        self.assertIsNone(self.auth.session(token))

    def test_roles_need_their_scope(self):
        for bad in ({"role": "boss"}, {"role": "district"}, {"role": "hospital"}):
            with self.assertRaises(auth.AuthError):
                self.auth.create("x", "long-enough", **bad)
        with self.assertRaisesRegex(auth.AuthError, "8"):
            self.auth.create("y", "short", "state")
        with self.assertRaisesRegex(auth.AuthError, "already"):
            self.auth.create("asha", "long-enough", "state")

    def test_first_run_makes_one_login_and_writes_it_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = auth.Auth(store.Store(":memory:"))
            path = fresh.first_run(Path(tmp))
            name, password = [line.split(": ", 1)[1] for line in path.read_text().splitlines()[:2]]
            self.assertTrue(fresh.login(name, password, "1.1.1.1"))
            self.assertIsNone(fresh.first_run(Path(tmp)))


class Database(unittest.TestCase):
    def test_an_incident_lands_in_the_tables(self):
        db = store.Store(":memory:")
        incident = {"id": "I001", "source": "bystander", "status": "accepted", "lat": 13.0,
                    "lon": 80.2, "district": "Chennai", "road": "NH32", "priority": "high",
                    "category": "head", "reports": [{"t": 1.0, "source": "bystander"}],
                    "refused": [{"id": "h1", "why": "CT not working"}],
                    "asking": {"id": "h2"}, "ambulance": {"id": "A01"},
                    "events": [{"t": 1.0, "what": "reported"}, {"t": 2.0, "what": "ambulance"},
                               {"t": 9.0, "what": "accepted"}]}
        db.save_incident(incident)
        db.save_incident(incident)  # saving again must not double anything
        self.assertEqual(db.count("accidents"), 1)
        self.assertEqual(db.count("incident_reports"), 1)
        self.assertEqual(db.count("hospital_responses"), 2)
        self.assertEqual(db.count("dispatch_records"), 1)
        db.clear_incidents()
        self.assertEqual(db.count("accidents"), 0)

    def test_the_latest_phone_check_wins(self):
        db = store.Store(":memory:")
        db.add_check("h1", {"ct_day": "yes"}, "asha", "2026-12-01", "")
        db.add_check("h1", {"ct_day": "no"}, "asha", "2026-12-20", "scanner down")
        self.assertEqual(db.checks()["h1"]["caps"], {"ct_day": "no"})
        self.assertEqual(db.checks()["h1"]["checked_on"], "2026-12-20")

    def test_reference_tables(self):
        db = store.Store(":memory:")
        db.replace_places([{"id": "h1", "kind": "hospital", "name": "A", "ta": "", "lat": 1,
                            "lon": 2, "phone": "", "flags": ["major"], "district": "Salem"},
                           {"id": "p1", "kind": "police", "name": "P", "ta": "", "lat": 1,
                            "lon": 2, "phone": "", "flags": []},
                           {"id": "f1", "kind": "fire", "name": "F", "ta": "", "lat": 1,
                            "lon": 2, "phone": "", "flags": []}])
        self.assertEqual([db.count(t) for t in ("hospitals", "police_stations", "fire_stations")],
                         [1, 1, 1])


if __name__ == "__main__":
    unittest.main()
