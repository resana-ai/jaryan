import uuid
from typing import Annotated

from fastapi import Depends
from jaryan_common.core_auth import Principal, require_person
from jaryan_common.db import get_db
from jaryan_common.errors import Problem, get_locale
from jaryan_common.models import Source
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

Db = Annotated[AsyncSession, Depends(get_db)]
Locale = Annotated[str, Depends(get_locale)]
# a claim gives power over a source, so an agent may not make one for its person
Owner = Annotated[Principal, Depends(require_person("jaryan.sources:write", human_only=True))]
OpsReader = Annotated[Principal, Depends(require_person("jaryan.ops:read", human_only=True))]
OpsWriter = Annotated[Principal, Depends(require_person("jaryan.ops:write", human_only=True))]


async def find_source(db: AsyncSession, source_id: str, *, lock: bool = False) -> Source:
    """A malformed id is answered like a missing row."""
    try:
        ident = uuid.UUID(source_id)
    except ValueError as exc:
        raise Problem(404, "source-not-found") from exc
    query = select(Source).where(Source.id == ident).options(selectinload(Source.policy))
    if lock:
        query = query.with_for_update(of=Source).execution_options(populate_existing=True)
    source = (await db.execute(query)).scalar_one_or_none()
    if source is None:
        raise Problem(404, "source-not-found")
    return source
