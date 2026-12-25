"""The manifest, the events and the MCP tools say the same thing, and the published contracts match the code."""

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = yaml.safe_load((ROOT / "deploy/resana/product.yaml").read_text(encoding="utf-8"))
CONTRACTS = ROOT / "specs/001-jaryan-mvp/contracts"
CODE = [
    p
    for top in ("services", "libs/jaryan-common")
    for p in (ROOT / top).rglob("*.py")
    if "tests" not in p.parts and ".venv" not in p.parts and "node_modules" not in p.parts
]


def test_contract_files_match_the_code():
    done = subprocess.run(  # noqa: S603
        [sys.executable, "scripts/write-contracts.py", "--check"], cwd=ROOT, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_mcp_tools_are_those_of_the_manifest():
    offered = {t["name"] for t in json.loads((CONTRACTS / "mcp-tools.json").read_text(encoding="utf-8"))["tools"]}
    assert offered == set(MANIFEST["tools"])


def test_only_declared_events_are_published():
    named = {
        found
        for path in CODE
        for found in re.findall(r'"(jaryan\.(?:job|alert|card|source|user|bot)\.[a-z_.]+)"', path.read_text())
    }
    assert named == set(MANIFEST["events"]["publishes"])


def test_every_declared_event_is_consumed():
    consumer = (ROOT / "services/jaryan-api/app/events/consumer.py").read_text(encoding="utf-8")
    for type_ in MANIFEST["events"]["consumes"]:
        assert f'"{type_}"' in consumer, type_


def test_every_published_event_has_a_schema():
    files = {p.stem for p in (ROOT / "contracts/events").glob("*.json")}
    assert files == set(MANIFEST["events"]["publishes"])
