import os
import sys

# Ensure jaryan-normalizer is first in sys.path and app namespace is clean
NORMALIZER_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while NORMALIZER_ROOT in sys.path:
    sys.path.remove(NORMALIZER_ROOT)
sys.path.insert(0, NORMALIZER_ROOT)

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]

sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tests", "support"))

from jaryan_testkit import add_job, core, database_url, session, sessions  # noqa: E402, F401
