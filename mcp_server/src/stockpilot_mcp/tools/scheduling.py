"""Rosters: the automatic scheduler, manual changes, punches, cancellations and
open shifts that colleagues can claim."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Any

from fastmcp.exceptions import ToolError
from pydantic import Field

from ..session import EMPLOYEE, Api, Services, can, current_user
from ._common import (DESTRUCTIVE, READ, WRITE, BranchArg, DateArg, EmployeeType, OptionalDate,
                      hhmm, iso_date)


def _roster(raw: list) -> list:
    """Compact the roster: per shift, coverage per role, who's on it, estimated cost."""
    out = []
    for block in raw or []:
        shift = block["shift"]
        out.append({
            "shift": {"id": shift["id"], "name": shift["name"], "day": shift["day"],
                      "start": shift["start_time"], "end": shift["end_time"]},
            "estimated_cost": round(shift.get("estimated_pay") or 0, 2),
            "coverage": block.get("summary"),
            "staff": {role: [{"name": f"{p.get('first_name', '')} {p.get('last_name', '')}".strip(),
                              "employee_id": p.get("id"), "schedule_id": p.get("schedule_id"),
                              "hours_this_week": round(p.get("this_week_working_hours") or 0, 1),
                              "pay": round(p.get("pay") or 0, 2)} for p in people]
                      for role, people in (block.get("scheduled_employees") or {}).items()},
        })
    return out


def register(mcp, svc: Services, api: Api) -> None:
    # --------------------------------------------------------- the roster
    @mcp.tool(auth=can("branch_schedule", "read"), annotations=READ, tags={"scheduling"})
    async def get_roster(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """Who works which shift on a day, coverage vs. required staff per role, and the
        estimated labour cost (including weekly overtime)."""
        return _roster(await api.get(f"schedule/branch-schedule/{iso_date(day)}/", branch_id=branch_id))

    @mcp.tool(auth=can("branch_schedule", "create"), annotations=WRITE, tags={"scheduling"})
    async def generate_roster(day: DateArg, branch_id: BranchArg = None) -> Any:
        """AUTOMATIC SCHEDULING: build the whole roster for a day in one step. For each
        shift and role it needs, StockPilot picks available staff of this branch, skips
        anyone who already worked 3 days in a row, prefers whoever worked the fewest hours
        in the last two weeks (fairness), and estimates the cost with overtime. All or
        nothing. Fails if the day already has a roster (clear_roster first)."""
        result = _roster(await api.post(f"schedule/branch-schedule/{iso_date(day)}/", branch_id=branch_id))
        gaps = [{"shift": s["shift"]["name"], "role": c["employee_type"], "missing": c["required"] - c["assigned"]}
                for s in result for c in s["coverage"] or [] if c["assigned"] < c["required"]]
        return {"day": iso_date(day), "roster": result, "understaffed": gaps,
                "total_estimated_cost": round(sum(s["estimated_cost"] for s in result), 2)}

    @mcp.tool(auth=can("branch_schedule", "delete"), annotations=DESTRUCTIVE, tags={"scheduling"})
    async def clear_roster(day: DateArg, branch_id: BranchArg = None) -> Any:
        """Delete every assignment of a day (and its open-shift requests). Confirm first."""
        await api.delete(f"schedule/branch-schedule/{iso_date(day)}/", branch_id=branch_id)
        return {"cleared": iso_date(day)}

    @mcp.tool(auth=can("branch_schedule", "read"), annotations=READ, tags={"scheduling"})
    async def roster_dates(month: Annotated[int, Field(ge=1, le=12)], year: int,
                           branch_id: BranchArg = None) -> Any:
        """Dates in a month that already have a roster."""
        return await api.get("schedule/schedule-created/", params={"month": month, "year": year},
                             branch_id=branch_id)

    @mcp.tool(auth=can("available_employees", "read"), annotations=READ, tags={"scheduling"})
    async def find_available_staff(day: DateArg, shift_id: int, role: EmployeeType) -> Any:
        """Who of a role could still cover a shift on a day (available and not already on it)."""
        people = await api.get(f"schedule/available-employees/{iso_date(day)}/",
                               params={"shift": shift_id, "employee_type": role})
        return [{"employee_id": p["id"], "name": f"{p['first_name']} {p['last_name']}",
                 "role": p.get("employee_type")} for p in people]

    @mcp.tool(auth=can("employee_schedule", "create"), annotations=WRITE, tags={"scheduling"})
    async def assign_shift(day: DateArg, shift_id: int, employee_id: int) -> Any:
        """Put one employee on a shift by hand (the shift's weekday must match the date)."""
        return await api.post(f"schedule/employee-schedule/{iso_date(day)}/",
                              {"shift": shift_id, "employee": employee_id})

    @mcp.tool(auth=can("employee_schedule", "delete"), annotations=DESTRUCTIVE, tags={"scheduling"})
    async def unassign_shift(schedule_id: Annotated[int, Field(description="schedule_id from get_roster")]) -> Any:
        """Take one person off a shift."""
        await api.delete(f"schedule/employee-schedule/{schedule_id}/")
        return {"removed": schedule_id}

    # ---------------------------------------------------------- my shifts
    @mcp.tool(auth=[can("employee_schedule", "read"), EMPLOYEE], annotations=READ, tags={"me"})
    async def my_shifts(start: OptionalDate = None,
                        days: Annotated[int, Field(ge=1, le=31)] = 7) -> Any:
        """The user's own shifts for `days` days from `start` (default: the next 7 days)."""
        first = date.fromisoformat(iso_date(start))
        out = []
        for n in range(days):
            day = (first + timedelta(days=n)).isoformat()
            for s in await api.get(f"schedule/employee-schedule/{day}/"):
                shift = s["shift"]
                out.append({"date": day, "schedule_id": s["id"], "shift": shift["name"],
                            "start": shift["start_time"], "end": shift["end_time"],
                            "punch_in": s.get("punch_in"), "punch_out": s.get("punch_out")})
        return out

    @mcp.tool(auth=[can("employee_earning", "read"), EMPLOYEE], annotations=READ, tags={"me"})
    async def my_earnings() -> Any:
        """This week's punched hours and pay, including overtime after 40 hours."""
        return await api.get("schedule/employee-earning/")

    # ------------------------------------------------------------ punches
    @mcp.tool(auth=can("punch_in_out", "read"), annotations=READ, tags={"scheduling"})
    async def missed_punches(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """Shifts on a day where someone hasn't punched in or out (15-minute grace)."""
        return await api.get(f"schedule/punch-in-out/{iso_date(day)}/", branch_id=branch_id)

    @mcp.tool(auth=can("punch_in_out", "update"), annotations=WRITE, tags={"scheduling"})
    async def record_punch(
        day: DateArg, mobile_number: Annotated[str, Field(description="The employee's mobile number")],
        shift_id: int,
        punch_in: Annotated[str | None, Field(description="HH:MM")] = None,
        punch_out: Annotated[str | None, Field(description="HH:MM")] = None,
    ) -> Any:
        """Record an employee's punch in OR punch out time for a shift (one at a time)."""
        if bool(punch_in) == bool(punch_out):
            raise ToolError("Give exactly one of punch_in or punch_out.")
        body = {"mobile_number": mobile_number, "shift": shift_id}
        body["punch_in" if punch_in else "punch_out"] = hhmm(punch_in or punch_out)
        return await api.patch(f"schedule/punch-in-out/{iso_date(day)}/", body)

    # ------------------------------------------------------- cancellations
    @mcp.tool(auth=[can("cancel_request", "create"), EMPLOYEE], annotations=WRITE, tags={"me"})
    async def request_shift_cancellation(
        schedule_id: Annotated[int, Field(description="schedule_id from my_shifts")], reason: str,
    ) -> Any:
        """Ask to drop one of the user's own shifts. A manager (or the owner, for
        managers) approves or rejects it."""
        return await api.post("schedule/cancel-request/", {"schedule": schedule_id, "reason": reason})

    @mcp.tool(auth=[can("cancel_request", "read"), EMPLOYEE], annotations=READ, tags={"me"})
    async def my_cancellation_requests() -> Any:
        """The user's own cancellation requests and their status."""
        return await api.get("schedule/cancel-request/")

    @mcp.tool(auth=can("cancel_request_receive", "read"), annotations=READ, tags={"scheduling"})
    async def pending_cancellation_requests(branch_id: BranchArg = None) -> Any:
        """Cancellation requests waiting for this user's decision (staff requests for
        managers, managers' requests for the owner)."""
        reqs = await api.get("schedule/cancel-request/received/", branch_id=branch_id)
        return [r for r in reqs if r.get("is_approved") is None]

    @mcp.tool(auth=can("cancel_request", "update"), annotations=WRITE, tags={"scheduling"})
    async def decide_cancellation(request_id: int, approve: bool) -> Any:
        """Approve (the shift is cancelled) or reject a cancellation request."""
        return await api.patch(f"schedule/cancel-request/{request_id}/", {"is_approved": approve})

    # ------------------------------------------------------------ open shifts
    @mcp.tool(auth=can("schedule_request", "read"), annotations=READ, tags={"scheduling"})
    async def list_open_shifts(branch_id: BranchArg = None) -> Any:
        """Upcoming open shifts. For employees: ones for their role, with whether they're
        eligible (not already on it, not 3 days in a row) and whether it's filled."""
        return await api.get("schedule/schedule-request/", branch_id=branch_id)

    @mcp.tool(auth=can("schedule_request", "create"), annotations=WRITE, tags={"scheduling"})
    async def post_open_shift(shift_id: int, day: DateArg, role: EmployeeType) -> Any:
        """Advertise an extra slot on a shift. Everyone of that role at the branch is
        notified, and the first eligible person to claim it is scheduled."""
        return await api.post("schedule/schedule-request/", {"shift": shift_id, "date": iso_date(day),
                                                              "employee_type": role})

    @mcp.tool(auth=[can("schedule_request", "update"), EMPLOYEE], annotations=WRITE, tags={"me"})
    async def claim_open_shift(open_shift_id: Annotated[int, Field(description="id from list_open_shifts")]) -> Any:
        """Take an open shift. The user is scheduled immediately if still eligible."""
        current_user()
        return await api.patch(f"schedule/schedule-request/{open_shift_id}/")
