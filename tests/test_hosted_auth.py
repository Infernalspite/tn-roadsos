import unittest

from firstdoor import auth, hosted, store

PASSWORD = "test-password-1"


class SharedSessions(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.db = store.Store(":memory:", clock=lambda: self.now)
        auth.Auth(self.db).create("control", PASSWORD, "state")

    def copy(self, secret=b"s" * 32):
        return hosted.SharedAuth(self.db, secret, clock=lambda: self.now)

    def test_another_copy_reads_the_session(self):
        token = self.copy().login("control", PASSWORD, "visitor")
        self.assertEqual(self.copy().session(token)["role"], "state")

    def test_wrong_password_and_forged_tokens_are_refused(self):
        with self.assertRaises(auth.AuthError):
            self.copy().login("control", "not-the-password", "visitor")
        token = self.copy().login("control", PASSWORD, "visitor")
        self.assertIsNone(self.copy(b"x" * 32).session(token))
        self.assertIsNone(self.copy().session(token[:-1] + ("0" if token[-1] != "0" else "1")))
        self.assertIsNone(self.copy().session("nonsense"))

    def test_a_session_ends(self):
        token = self.copy().login("control", PASSWORD, "visitor")
        self.now += auth.SESSION_SECONDS + 1
        self.assertIsNone(self.copy().session(token))
