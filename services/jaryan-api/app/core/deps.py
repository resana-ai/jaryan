"""Who is calling, and the local row that everything they own hangs from."""

import uuid
from typing import Annotated

from fastapi import Depends, Request
from jaryan_common.core_auth import Principal, require_person
from jaryan_common.db import get_db
from jaryan_common.errors import Problem, get_locale
from sqlalchemy.ext.asyncio import AsyncSession

Db = Annotated[AsyncSession, Depends(get_db)]
Locale = Annotated[str, Depends(get_locale)]


def person(scope: str, *, human_only: bool = False) -> object:
    """The signed-in person (or an agent acting for them), with ``scope``."""
    return Depends(require_person(scope, human_only=human_only))


JobsReader = Annotated[Principal, person("jaryan.jobs:read")]
SavedReader = Annotated[Principal, person("jaryan.saved:read")]
SavedWriter = Annotated[Principal, person("jaryan.saved:write")]
AlertsReader = Annotated[Principal, person("jaryan.alerts:read")]
AlertsWriter = Annotated[Principal, person("jaryan.alerts:write")]
TrackerReader = Annotated[Principal, person("jaryan.tracker:read")]
TrackerWriter = Annotated[Principal, person("jaryan.tracker:write")]
SettingsReader = Annotated[Principal, person("jaryan.settings:read", human_only=True)]
SettingsWriter = Annotated[Principal, person("jaryan.settings:write", human_only=True)]
OpsReader = Annotated[Principal, person("jaryan.ops:read", human_only=True)]
OpsWriter = Annotated[Principal, person("jaryan.ops:write", human_only=True)]


def parse_id(value: str, slug: str) -> uuid.UUID:
    """A malformed id is answered like a missing row."""
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise Problem(404, slug) from exc


__all__ = ["Db", "Locale", "Principal", "Request", "parse_id"]
