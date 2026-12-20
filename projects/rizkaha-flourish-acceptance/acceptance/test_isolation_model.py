import unittest
from isolation_model import Store, Denied, FailClosed


class AcceptanceContract(unittest.TestCase):
    def test_save_reauth_read(self):
        s = Store()
        s.save_profile("uid-a", "uid-a", {"name": "A", "goal": "job"})
        # simulate sign-out / sign-in: fresh read from store, not cache
        self.assertEqual(s.read_profile("uid-a", "uid-a")["goal"], "job")

    def test_cross_user_read_denied(self):
        s = Store()
        s.save_profile("uid-a", "uid-a", {"name": "A"})
        with self.assertRaises(Denied):
            s.read_profile("uid-b", "uid-a")

    def test_cross_user_write_denied(self):
        s = Store()
        with self.assertRaises(Denied):
            s.save_profile("uid-b", "uid-a", {"name": "hijack"})

    def test_anonymous_denied(self):
        s = Store()
        with self.assertRaises(Denied):
            s.save_profile(None, "uid-a", {})
        with self.assertRaises(Denied):
            s.read_profile(None, "uid-a")

    def test_fail_closed_without_admin(self):
        s = Store(admin_configured=False)
        with self.assertRaises(FailClosed) as ctx:
            s.save_profile("uid-a", "uid-a", {"name": "A"})
        self.assertEqual(ctx.exception.status, 503)
        self.assertNotIn("uid-a", s.docs)  # no fake success, nothing stored

    def test_cleanup(self):
        s = Store()
        s.save_profile("uid-a", "uid-a", {"name": "A"})
        s.delete_profile("uid-a", "uid-a")
        with self.assertRaises(KeyError):
            s.read_profile("uid-a", "uid-a")


if __name__ == "__main__":
    unittest.main(verbosity=2)
