"""The one-string licence key (DEN1....) that the owner hands over and the setup wizard asks for."""
import importlib
import unittest

mod = importlib.import_module("modules.den_license.module")
LicenseError = importlib.import_module("modules.den_license.license").LicenseError


class LicenseKeyTests(unittest.TestCase):
    def test_round_trip(self):
        key = mod.pack_key("tok.en/+=", "PUBKEY+/==", "http://owner-mac:8791")
        self.assertTrue(key.startswith("DEN1."))
        self.assertEqual(mod.unpack_key(key), {"token": "tok.en/+=", "public_key": "PUBKEY+/==", "server_url": "http://owner-mac:8791"})

    def test_pasted_with_line_breaks_and_spaces(self):
        key = mod.pack_key("a", "b", "c")
        self.assertEqual(mod.unpack_key("  " + key[:10] + "\n " + key[10:] + "\r\n")["token"], "a")

    def test_bad_keys(self):
        for bad in ("", "hello", "DEN1.", "DEN1.!!!notbase64", "DEN2.abcd"):
            with self.assertRaises(LicenseError):
                mod.unpack_key(bad)


if __name__ == "__main__":
    unittest.main()
