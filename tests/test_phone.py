"""Checks that other devices need the password, and this Mac does not."""
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import phone  # noqa: E402
import server  # noqa: E402


class Phone(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, phone, "FOLDER", phone.FOLDER)
        phone.FOLDER = Path(folder.name) / "phone"

    def get(self, address, path="/", **options):
        # Without "with", so nothing is started and no model is loaded.
        return TestClient(server.app, base_url="http://127.0.0.1", client=(address, 5000)).get(path, **options)

    def test_this_mac_needs_no_password(self):
        self.assertEqual(self.get("127.0.0.1").status_code, 200)

    def test_other_devices_are_asked_for_it(self):
        for path in ("/", "/docs", "/openapi.json", "/lobster.ttf", "/speak"):
            with self.subTest(path):
                reply = self.get("192.168.1.20", path)
                self.assertEqual(reply.status_code, 401)
                self.assertIn("Basic", reply.headers["www-authenticate"])

    def test_wrong_password_is_refused(self):
        for auth in (("voice", "wrong"), ("voice", ""), ("voice", "λάθος")):
            with self.subTest(auth):
                self.assertEqual(self.get("192.168.1.20", auth=auth).status_code, 401)
        self.assertEqual(self.get("192.168.1.20", headers={"Authorization": "Basic !!!"}).status_code, 401)

    def test_right_password_opens_the_page(self):
        self.assertEqual(self.get("192.168.1.20", auth=("anyone", phone.password())).status_code, 200)

    def test_password_stays_the_same_and_private(self):
        first = phone.password()
        self.assertEqual(first, phone.password())
        self.assertGreaterEqual(len(first), 10)
        self.assertEqual((phone.FOLDER / "password.txt").stat().st_mode & 0o777, 0o600)

    def test_certificate_is_reused(self):
        cert, key = phone.certificate("test.local")
        made = cert.read_bytes()
        self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        self.assertEqual(phone.certificate("test.local")[0].read_bytes(), made)


if __name__ == "__main__":
    unittest.main()
