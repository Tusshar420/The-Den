import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent
DEN_COPY = SERVER.parent / "modules" / "den_license" / "license.py"


class LicenseCopyTest(unittest.TestCase):
    @unittest.skipUnless(DEN_COPY.is_file(), "not inside The Den's folder (e.g. on the host)")
    def test_same_as_the_dens_engine(self):
        self.assertEqual((SERVER / "license.py").read_bytes(), DEN_COPY.read_bytes(),
                         "server/license.py differs from modules/den_license/license.py - "
                         "run: python tools/sync_license.py")
