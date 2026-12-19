"""Reading one posting for the person who found it. The answer fills a form; nothing is kept."""

from typing import Annotated, Self

from fastapi import APIRouter, Depends
from jaryan_common.core_auth import Principal, require_person
from jaryan_common.pace import allow
from pydantic import BaseModel, Field, HttpUrl, model_validator

from app import reading
from app.handlers.deps import Db

router = APIRouter(prefix="/sources", tags=["Reading"])
# a person reads a link by hand; more than this is a machine
PAGES = 10
Person = Annotated[Principal, Depends(require_person("jaryan.tracker:write"))]


class PostingIn(BaseModel):
    text: str | None = Field(default=None, min_length=20, max_length=20_000)
    url: HttpUrl | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.text is None) == (self.url is None):
            raise ValueError("send text or url")
        return self


class Found(BaseModel):
    rule: str
    quote: str


class PostingRead(BaseModel):
    title: str
    company: str | None
    city: str | None
    remote_mode: str | None
    employment_type: str | None
    seniority_level: str | None
    salary_min: int | None  # rials a month
    salary_max: int | None
    skills: list[str]
    warnings: list[Found]
    only_title: bool  # the page gave no text that surely belongs to the posting
    url: str | None  # where the link led in the end


@router.post("/read-posting", response_model=PostingRead)
async def read_posting(body: PostingIn, db: Db, principal: Person) -> PostingRead:
    if body.text is not None:
        return PostingRead(**reading.fields(reading.from_text(body.text)), url=None)
    await allow(db, "read", principal.sub, most=PAGES)
    address, markup = await reading.fetch(db, str(body.url))
    return PostingRead(**reading.fields(reading.from_page(markup)), url=address)
