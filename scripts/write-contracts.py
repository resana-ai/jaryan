"""Writes what the running code offers into specs/001-jaryan-mvp/contracts: the two REST APIs and the MCP tools.

uv run python scripts/write-contracts.py           write them
uv run python scripts/write-contracts.py --check   fail if they no longer match the code (this is what CI runs)
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "specs" / "001-jaryan-mvp" / "contracts"
OPENAPI = "import json; from app.main import app; print(json.dumps(app.openapi()))"
TOOLS = """
import anyio, json
from app.mcp import build_mcp
from app.mcp.actions import table
from app.mcp.tools import CLASSES
server, _ = build_mcp()
tools = anyio.run(server.list_tools)
shown = [t.model_dump(mode="json", exclude_none=True, by_alias=True) for t in tools]
print(json.dumps({"table": table(CLASSES), "tools": shown}))
"""


def _ask(service: str, code: str) -> dict:
    """Each service calls its package ``app``, so each is asked in a process of its own."""
    env = {**os.environ, "ROOT_PATH": "", "PYTHONWARNINGS": "ignore"}
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        cwd=ROOT / "services" / service,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip().splitlines()[-1])


def contracts() -> dict[str, str]:
    def as_yaml(document: dict) -> str:
        return yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110)

    mcp = _ask("jaryan-api", TOOLS)
    table = mcp.pop("table")
    return {
        "rest-api.yaml": as_yaml(_ask("jaryan-api", OPENAPI)),
        "sources-api.yaml": as_yaml(_ask("jaryan-sources", OPENAPI)),
        "mcp-tools.json": json.dumps(mcp, ensure_ascii=False, indent=2) + "\n",
        "../../../docs/agent-actions.md": table,
    }


def main() -> int:
    check, stale = "--check" in sys.argv, []
    for name, text in contracts().items():
        path = CONTRACTS / name
        if check and (not path.exists() or path.read_text(encoding="utf-8") != text):
            stale.append(name)
        elif not check:
            path.write_text(text, encoding="utf-8")
    if stale:
        print(f"out of date: {', '.join(stale)}. Run scripts/write-contracts.py")
    return bool(stale)


if __name__ == "__main__":
    sys.exit(main())
