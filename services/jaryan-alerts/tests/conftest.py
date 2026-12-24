import os
import sys

# Ensure jaryan-alerts is first in sys.path and app namespace is clean
ALERTS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while ALERTS_ROOT in sys.path:
    sys.path.remove(ALERTS_ROOT)
sys.path.insert(0, ALERTS_ROOT)

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]

sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tests", "support"))

from jaryan_testkit import add_job, core, database_url, session, sessions  # noqa: E402, F401
