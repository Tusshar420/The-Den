"""Copy the Den's licence engine (modules/den_license/license.py) into server/license.py.

Run it before a deploy if the Den's copy changed. tests/test_license_copy.py fails until you do.
"""

import shutil
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent
SOURCE = SERVER.parent / "modules" / "den_license" / "license.py"

if __name__ == "__main__":
    if not SOURCE.is_file():
        sys.exit(f"Can't find {SOURCE}. Run this from inside The Den's folder.")
    target = SERVER / "license.py"
    if target.is_file() and target.read_bytes() == SOURCE.read_bytes():
        print("license.py is already the same as the Den's copy.")
    else:
        shutil.copyfile(SOURCE, target)
        print("license.py updated from the Den's copy.")
