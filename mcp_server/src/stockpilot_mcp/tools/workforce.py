"""Staff, their availability, pay rates, shifts and how many people each shift needs."""

from __future__ import annotations

from typing import Annotated, Any

from fastmcp.exceptions import ToolError
from pydantic import Field

from ..session import EMPLOYEE, Api, Services, can
from ._common import (DESTRUCTIVE, IDEMPOTENT, READ, WRITE, BranchArg, EmployeeType, TimeArg, Weekday,
                      hhmm)


def _employee(e: dict) -> dict:
    return {"id": e["id"], "name": f"{e.get('first_name', '')} {e.get('last_name', '')}".strip(),
            "role": e.get("employee_type"), "employee_id": e.get("employee_id"),
            "mobile_number": e.get("mobile_number"), "email": e.get("email")}


def register(mcp, svc: Services, api: Api) -> None:
    # ---------------------------------------------------------------- staff
    @mcp.tool(auth=can("employee", "read"), annotations=READ, tags={"staff"})
    async def list_employees(role: EmployeeType | None = None, branch_id: BranchArg = None) -> Any:
        """Staff of the branch (id, name, role, employee id, contact)."""
        staff = [_employee(e) for e in await api.get("user/employee/", branch_id=branch_id)]
        return [e for e in staff if not role or e["role"] == role]

    @mcp.tool(auth=can("employee", "create"), annotations=WRITE, tags={"staff"})
    async def add_employee(
        first_name: str, last_name: str,
        mobile_number: Annotated[str, Field(description="Their sign-in id")],
        employee_id: Annotated[str, Field(description="Staff number, unique in the branch")],
        role: EmployeeType,
        email: str | None = None,
        branch_id: BranchArg = None,
    ) -> Any:
        """Hire someone. Only the owner can add managers. They get a temporary password
        and should change it in the web app on first sign-in."""
        body = {"first_name": first_name, "last_name": last_name, "mobile_number": mobile_number,
                "employee_id": employee_id, "employee_type": role, "email": email}
        return _employee(await api.post("user/employee/", body, branch_id=branch_id))

    # --------------------------------------------------------- availability
    @mcp.tool(auth=can("availability", "read"), annotations=READ, tags={"staff", "scheduling"})
    async def list_availability(branch_id: BranchArg = None) -> Any:
        """When people can work. Employees see their own slots; owners see the branch's.
        The automatic roster only picks people whose availability covers the whole shift."""
        return await api.get("user/availability/", branch_id=branch_id)

    @mcp.tool(auth=[can("availability", "create"), EMPLOYEE], annotations=WRITE, tags={"staff", "scheduling"})
    async def add_my_availability(day: Weekday, start_time: TimeArg, end_time: TimeArg) -> Any:
        """Declare a weekly slot when the user can work, e.g. Monday 09:00-18:00."""
        return await api.post("user/availability/", {"day": day, "start_time": hhmm(start_time),
                                                      "end_time": hhmm(end_time)})

    @mcp.tool(auth=can("availability", "delete"), annotations=DESTRUCTIVE, tags={"staff", "scheduling"})
    async def delete_availability(availability_id: int) -> Any:
        """Remove an availability slot (ids from list_availability)."""
        await api.delete(f"user/availability/{availability_id}/")
        return {"deleted": availability_id}

    # ---------------------------------------------------------------- pay
    @mcp.tool(auth=can("employee_pay", "read"), annotations=READ, tags={"staff"})
    async def list_pay_rates(branch_id: BranchArg = None) -> Any:
        """Hourly pay and overtime premium (%) for each role at the branch. Overtime
        applies after 40 hours a week."""
        return await api.get("restaurant/emp-pay/", branch_id=branch_id)

    @mcp.tool(auth=can("employee_pay", "update"), annotations=IDEMPOTENT, tags={"staff"})
    async def set_pay_rate(
        role: EmployeeType,
        pay_per_hour: Annotated[int | None, Field(ge=0)] = None,
        overtime_extra_pay_percent: Annotated[int | None, Field(ge=0, le=100)] = None,
        branch_id: BranchArg = None,
    ) -> Any:
        """Change a role's hourly pay and/or overtime premium. Managers can't change the
        managers' own rate (only the owner can)."""
        rates = await api.get("restaurant/emp-pay/", branch_id=branch_id)
        rate = next((r for r in rates if r["employee_type"] == role), None)
        if rate is None:
            raise ToolError(f"No pay rate found for {role}.")
        body = {k: v for k, v in {"pay_per_hour": pay_per_hour,
                                   "overtime_extra_pay_percent": overtime_extra_pay_percent}.items() if v is not None}
        if not body:
            raise ToolError("Give pay_per_hour and/or overtime_extra_pay_percent.")
        return await api.patch(f"restaurant/emp-pay/{rate['id']}/", body)

    # -------------------------------------------------------------- shifts
    @mcp.tool(auth=can("shift", "read"), annotations=READ, tags={"scheduling"})
    async def list_shifts(day: Weekday | None = None, branch_id: BranchArg = None) -> Any:
        """The branch's weekly shift pattern (name, weekday, start and end time)."""
        shifts = await api.get("restaurant/shift/", branch_id=branch_id)
        return [s for s in shifts if not day or s["day"] == day]

    @mcp.tool(auth=can("shift", "create"), annotations=WRITE, tags={"scheduling"})
    async def create_shift(name: str, day: Weekday, start_time: TimeArg, end_time: TimeArg,
                           branch_id: BranchArg = None) -> Any:
        """Add a weekly shift. Shifts last at least 8 hours and can't overlap on the same
        day. Staffing needs start at 0: set them with set_shift_staffing."""
        return await api.post("restaurant/shift/", {"name": name, "day": day, "start_time": hhmm(start_time),
                                                     "end_time": hhmm(end_time)}, branch_id=branch_id)

    @mcp.tool(auth=can("shift", "update"), annotations=IDEMPOTENT, tags={"scheduling"})
    async def update_shift(shift_id: int, name: str | None = None, day: Weekday | None = None,
                           start_time: str | None = None, end_time: str | None = None) -> Any:
        """Rename or retime a shift."""
        current = next((s for s in await api.get("restaurant/shift/") if s["id"] == shift_id), None)
        body = {"name": name or (current or {}).get("name"), "day": day or (current or {}).get("day"),
                "start_time": hhmm(start_time) if start_time else (current or {}).get("start_time"),
                "end_time": hhmm(end_time) if end_time else (current or {}).get("end_time")}
        return await api.patch(f"restaurant/shift/{shift_id}/", {k: v for k, v in body.items() if v})

    @mcp.tool(auth=can("shift", "delete"), annotations=DESTRUCTIVE, tags={"scheduling"})
    async def delete_shift(shift_id: int) -> Any:
        """Delete a shift and everything scheduled on it. Confirm with the user first."""
        await api.delete(f"restaurant/shift/{shift_id}/")
        return {"deleted": shift_id}

    @mcp.tool(auth=can("emp_requirement", "read"), annotations=READ, tags={"scheduling"})
    async def get_shift_staffing(shift_id: int) -> Any:
        """How many people of each role a shift needs."""
        return await api.get(f"restaurant/emp-requirement/{shift_id}/")

    @mcp.tool(auth=can("emp_requirement", "update"), annotations=IDEMPOTENT, tags={"scheduling"})
    async def set_shift_staffing(shift_id: int, role: EmployeeType,
                                 count: Annotated[int, Field(ge=0, le=50)]) -> Any:
        """Set how many people of a role a shift needs (used by generate_roster)."""
        reqs = await api.get(f"restaurant/emp-requirement/{shift_id}/")
        req = next((r for r in reqs if r["employee_type"] == role), None)
        if req is None:
            raise ToolError(f"Shift {shift_id} not found.")
        return await api.patch(f"restaurant/emp-requirement/{req['id']}/", {"count": count})
