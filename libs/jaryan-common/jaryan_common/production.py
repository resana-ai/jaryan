"""With ``ENVIRONMENT=production`` a service refuses to start on settings that are missing, local or an example."""

import os
import sys
from collections.abc import Mapping
from urllib.parse import urlsplit

WEAK = {"password", "postgres", "changeme", "secret"}


def _database(env: Mapping[str, str]) -> list[str]:
    url = urlsplit(env.get("DATABASE_URL", ""))
    password = url.password or ""
    return ["DATABASE_URL"] if password in WEAK | {"", url.username} else []


def _core(env: Mapping[str, str]) -> list[str]:
    secret = env.get("CORE_CLIENT_SECRET", "")
    wrong = [] if env.get("CORE_API_URL") else ["CORE_API_URL"]
    return wrong + (["CORE_CLIENT_SECRET"] if len(secret) < 16 or secret.endswith("dev-secret") else [])


def _public(env: Mapping[str, str], names: list[str]) -> list[str]:
    return [name for name in names if not env.get(name, "").startswith("https://")]


def unfit(
    env: Mapping[str, str], *, database: bool = True, core: bool = False, public: tuple[str, ...] = ()
) -> list[str]:
    """The names of what is wrong, never the values. Empty outside production."""
    if env.get("ENVIRONMENT") != "production":
        return []
    wrong = _database(env) if database else []
    if core:
        wrong += _core(env)
    wrong += _public(env, list(public))
    if env.get("LOG_LEVEL", "").upper() == "DEBUG":
        wrong.append("LOG_LEVEL")
    return wrong


def check(*needed: str, database: bool = True, core: bool = False, public: tuple[str, ...] = ()) -> None:
    """First line of every service. ``needed`` are further variables that only have to be there."""
    wrong = unfit(os.environ, database=database, core=core, public=public)
    if os.environ.get("ENVIRONMENT") == "production":
        wrong += [name for name in needed if not os.environ.get(name)]
        origins = os.environ.get("ALLOWED_ORIGINS", "")
        if "ALLOWED_ORIGINS" in needed and ("*" in origins or "http://" in origins):
            wrong.append("ALLOWED_ORIGINS")
    if wrong:
        sys.exit(f"not fit for production, set: {', '.join(dict.fromkeys(wrong))}")
