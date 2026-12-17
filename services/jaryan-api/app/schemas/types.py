"""Field types of answers."""

from datetime import datetime
from typing import Annotated

from jaryan_common.clock import iso
from pydantic import PlainSerializer, WithJsonSchema

# a moment in an answer: with its "Z", or a browser would read it as the hour of its own time zone
Utc = Annotated[
    datetime,
    PlainSerializer(iso, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "format": "date-time"}, mode="serialization"),
]
