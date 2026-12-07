"""Shared bits for tool modules: annotations, typed choices and input validation."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Annotated, Literal

from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

# Tool annotations are hints every MCP client understands. Claude, ChatGPT etc. use
# them to decide when to ask the human for confirmation before running a tool.
READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
IDEMPOTENT = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)
DESTRUCTIVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)

# The API's own vocabularies (utils/choices.py in the backend)
Weekday = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EmployeeType = Literal["manager", "supervisor", "cashier", "cook"]
QuantityMetric = Literal["Unit", "Gram", "Kilogram", "Ltr", "Ml"]
UsageMetric = Literal["Unit", "Gram", "Ml", "Piece"]
Condition = Literal["Good", "Expired"]
ReadingTime = Literal["morning", "afternoon", "evening"]

DateArg = Annotated[str, Field(description="YYYY-MM-DD, or 'today' / 'tomorrow' / 'yesterday'")]
OptionalDate = Annotated[str | None, Field(description="YYYY-MM-DD, or 'today' / 'tomorrow' (default today)")]
TimeArg = Annotated[str, Field(description="24-hour time HH:MM, e.g. 09:30")]
BranchArg = Annotated[int | None, Field(
    description="Owners only: branch to use instead of the active one (see list_branches).")]

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def iso_date(value: str | None, field: str = "date") -> str:
    if not value or value.lower() == "today":
        return date.today().isoformat()
    shortcuts = {"tomorrow": 1, "yesterday": -1}
    if value.lower() in shortcuts:
        return (date.today() + timedelta(days=shortcuts[value.lower()])).isoformat()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ToolError(f"{field} must be YYYY-MM-DD, got {value!r}") from exc


def hhmm(value: str, field: str = "time") -> str:
    value = value.strip()
    if len(value) == 4 and value[1] == ":":
        value = "0" + value
    if not _TIME.match(value):
        raise ToolError(f"{field} must be HH:MM (24 h), got {value!r}")
    return value


def weekday_of(day: str) -> str:
    return date.fromisoformat(day).strftime("%A")
