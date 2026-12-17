"""A long list comes in parts, and every answer says which rows it holds and how to get the others."""

from typing import Annotated, Any

from pydantic import Field

ROWS = 20  # what one answer lists
Part = Annotated[
    int, Field(ge=1, le=500, description=f"A long list comes {ROWS} rows at a time: 2 gives rows 21 to 40")
]


def rows_of(first: int, count: int, total: int) -> str:
    """``first`` counts from 0."""
    return f"{first + 1}-{first + count} of {total}" if count else f"0 of {total}"


def part_of(rows: list[Any], part: int, total: int) -> tuple[list[Any], dict[str, Any]]:
    """The rows of this part, and what to say about them. ``total`` may be more than ``rows`` holds."""
    first = (part - 1) * ROWS
    shown = rows[first : first + ROWS]
    said: dict[str, Any] = {"total": total, "shown": rows_of(first, len(shown), total)}
    if first + ROWS < len(rows):
        said["more"] = f"Call again with part {part + 1} for the next rows."
    elif total > len(rows):
        said["more"] = f"Only the first {len(rows)} can be listed: narrow the search to see others."
    elif not shown and rows:
        said["more"] = f"There are only {total} rows."
    return shown, said
