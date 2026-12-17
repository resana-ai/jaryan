"""How a person arranged their board: lanes, colours and fields."""

from typing import Annotated, Literal

from fastapi import APIRouter, status
from jaryan_common.models import Pipeline, TrackerItem
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import update

from app.core.deps import Db, TrackerReader, TrackerWriter
from app.handlers.tracker import TrackerStage
from app.services import people, pipeline

router = APIRouter(prefix="/me/pipeline", tags=["Tracker"])
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Lane(BaseModel):
    key: str | None = Field(default=None, max_length=20, description="Left out for a new lane")
    name: Name | None = Field(default=None, description="null: the usual name of the stage, in the reader's language")
    tone: Literal["neutral", "info", "success", "warning", "danger"] = "neutral"
    stage: TrackerStage


class OwnField(BaseModel):
    key: str | None = Field(default=None, max_length=20, description="Left out for a new field")
    name: Name
    kind: Literal["text", "number", "date", "link", "choice"] = "text"
    options: list[Name] = Field(default=[], max_length=20)


class PipelineUpdate(BaseModel):
    lanes: list[Lane] = Field(min_length=6, max_length=14)
    fields: list[OwnField] = Field(default=[], max_length=12)
    version: int = Field(description="The version you last saw")


class LaneResponse(Lane):
    key: str


class OwnFieldResponse(OwnField):
    key: str


class PipelineResponse(BaseModel):
    lanes: list[LaneResponse]
    fields: list[OwnFieldResponse]
    version: int  # 0: the board everybody starts with


def _shown(board: Pipeline) -> PipelineResponse:
    return PipelineResponse.model_validate({"lanes": board.lanes, "fields": board.fields, "version": board.version})


@router.get("", response_model=PipelineResponse)
async def get_pipeline(db: Db, principal: TrackerReader) -> PipelineResponse:
    user = await people.local_user(db, principal)
    return _shown(await pipeline.of(db, user.id))


@router.put("", response_model=PipelineResponse)
async def save_pipeline(body: PipelineUpdate, db: Db, principal: TrackerWriter) -> PipelineResponse:
    """The whole board. Cards of a removed lane go to the first lane of its stage; a removed field is deleted."""
    user = await people.local_user(db, principal, lock=True)
    sent = body.model_dump(mode="json")
    return _shown(await pipeline.save(db, user, **sent))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def reset_pipeline(db: Db, principal: TrackerWriter) -> None:
    """Back to the usual board. The cards stay in their stages; what the person's own fields held is deleted."""
    user = await people.local_user(db, principal, lock=True)
    board = await pipeline.of(db, user.id)
    if board.version:
        await db.delete(board)
        await db.execute(update(TrackerItem).where(TrackerItem.user_id == user.id).values(lane=None, extra=None))
