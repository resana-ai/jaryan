import os
import sys

BOT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while BOT_ROOT in sys.path:
    sys.path.remove(BOT_ROOT)
sys.path.insert(0, BOT_ROOT)

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]
