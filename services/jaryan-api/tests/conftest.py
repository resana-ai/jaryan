import os
import sys

# Ensure jaryan-api is first in sys.path and app namespace is clean
API_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while API_ROOT in sys.path:
    sys.path.remove(API_ROOT)
sys.path.insert(0, API_ROOT)
sys.path.insert(1, os.path.join(API_ROOT, "..", "..", "tests", "support"))

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]

import httpx  # noqa: E402
import pytest  # noqa: E402
from jaryan_testkit import add_job, core, database_url, session, sessions  # noqa: E402, F401


@pytest.fixture
async def api(sessions):  # noqa: F811
    from app.main import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost:9310") as client:
        yield client
