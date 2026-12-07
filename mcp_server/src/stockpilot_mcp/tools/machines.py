"""Kitchen machines (freezers, fryers...) and their temperature readings."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from ..session import Api, Services, can
from ._common import DESTRUCTIVE, READ, WRITE, BranchArg, OptionalDate, ReadingTime, iso_date


def register(mcp, svc: Services, api: Api) -> None:
    @mcp.tool(auth=can("machine", "read"), annotations=READ, tags={"machines"})
    async def list_machines(branch_id: BranchArg = None) -> Any:
        """Machines of the branch with their safe range (lower/upper bound) and normal level."""
        return await api.get("restaurant/machine/", branch_id=branch_id)

    @mcp.tool(auth=can("machine", "create"), annotations=WRITE, tags={"machines"})
    async def add_machine(
        name: str,
        lower_bound: Annotated[int, Field(description="Lowest safe reading, e.g. -25")],
        upper_bound: Annotated[int, Field(description="Highest safe reading, e.g. -15")],
        normal_level: int,
        branch_id: BranchArg = None,
    ) -> Any:
        """Register a machine to monitor (readings in Celsius)."""
        body = {"name": name, "lower_bound": lower_bound, "upper_bound": upper_bound,
                "normal_level": normal_level, "metric": "Celsius"}
        return await api.post("restaurant/machine/", body, branch_id=branch_id)

    @mcp.tool(auth=can("machine", "delete"), annotations=DESTRUCTIVE, tags={"machines"})
    async def delete_machine(machine_id: int) -> Any:
        """Remove a machine and its reading history. Confirm with the user first."""
        await api.delete(f"restaurant/machine/{machine_id}/")
        return {"deleted": machine_id}

    @mcp.tool(auth=can("machine_condition", "update"), annotations=WRITE, tags={"machines"})
    async def record_machine_reading(machine_id: int, when: ReadingTime, value: int) -> Any:
        """Log today's morning, afternoon or evening reading. Out-of-range values alert
        the branch's managers by push notification. Each slot can be recorded once."""
        await api.patch(f"restaurant/machine-condition/{machine_id}/", {"when": when, "value": value})
        return {"recorded": {"machine_id": machine_id, "when": when, "value": value}}

    @mcp.tool(auth=can("machine_condition", "read"), annotations=READ, tags={"machines"})
    async def machine_history(machine_id: int) -> Any:
        """The last 10 days of readings for one machine, with its safe range."""
        return await api.get(f"restaurant/machine-condition/chart/{machine_id}/")

    @mcp.tool(auth=can("machine_condition", "read"), annotations=READ, tags={"machines"})
    async def machine_readings_on(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """All machine readings of the branch on one day."""
        return await api.get(f"restaurant/machine-condition/overall/{iso_date(day)}/", branch_id=branch_id)

    @mcp.tool(auth=can("machine_condition", "read"), annotations=READ, tags={"machines"})
    async def abnormal_machine_readings(branch_id: BranchArg = None) -> Any:
        """Every reading that fell outside its machine's safe range, newest first."""
        return await api.get("restaurant/machine-condition/overall/abnormal/", branch_id=branch_id)
