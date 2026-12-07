"""Inventory: raw materials, and the QR-labelled boxes of stock that move between
stages (e.g. Store -> Kitchen) first-in-first-out."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastmcp.exceptions import ToolError
from pydantic import Field

from ..session import SIGNED_IN, Api, Services, can
from ._common import DESTRUCTIVE, READ, WRITE, BranchArg, Condition, QuantityMetric, UsageMetric

QrId = Annotated[str, Field(description="The code printed on the QR label (25 characters)")]


def _box(q: dict) -> dict:
    rm = q.get("raw_material") or {}
    return {"qr_id": q["id"], "material": rm.get("name"), "raw_material_id": rm.get("id"),
            "stage": q.get("stage"), "condition": q.get("condition"), "expiry_at": q.get("expiry_at"),
            "available_percent": q.get("available_percent"), "location": q.get("location"),
            "cost": q.get("cost"), "last_scanned_at": q.get("last_scanned_at"), "scanned_by": q.get("scanned_by")}


def register(mcp, svc: Services, api: Api) -> None:
    @mcp.tool(auth=SIGNED_IN, annotations=READ, tags={"inventory"})
    async def inventory_options(branch_id: BranchArg = None) -> Any:
        """Lookup lists for the other tools: the branch's stages (with ids), quantity and
        usage units, conditions, staff roles and machine units."""
        return await api.get("inventory/add-info/", branch_id=branch_id)

    @mcp.tool(auth=can("raw_material", "read"), annotations=READ, tags={"inventory"})
    async def list_raw_materials(branch_id: BranchArg = None) -> Any:
        """Raw materials of the branch (pack size, units) with how many boxes are at each stage."""
        return await api.get("inventory/raw-material/", branch_id=branch_id)

    @mcp.tool(auth=can("raw_material", "create"), annotations=WRITE, tags={"inventory"})
    async def add_raw_material(
        name: str,
        quantity: Annotated[int, Field(gt=0, description="Pack size, e.g. 5 for a 5 kg sack")],
        quantity_metric: QuantityMetric,
        usage_metric: Annotated[UsageMetric, Field(description="Unit recipes use, e.g. Gram")],
        usage: Annotated[int | None, Field(description="Pieces per pack (for Piece usage)")] = None,
        branch_id: BranchArg = None,
    ) -> Any:
        """Register a new raw material (a kind of product the branch stocks)."""
        body = {"name": name, "quantity": quantity, "quantity_metric": quantity_metric,
                "usage_metric": usage_metric, "usage": usage}
        return await api.post("inventory/raw-material/", body, branch_id=branch_id)

    @mcp.tool(auth=can("raw_material", "delete"), annotations=DESTRUCTIVE, tags={"inventory"})
    async def delete_raw_material(raw_material_id: int) -> Any:
        """Delete a raw material. Its QR labels are released for reuse. Confirm with the user first."""
        await api.delete(f"inventory/raw-material/{raw_material_id}/")
        return {"deleted": raw_material_id}

    @mcp.tool(auth=can("stock", "read"), annotations=READ, tags={"inventory"})
    async def list_stock(
        material: Annotated[str | None, Field(description="Filter by raw material name (contains)")] = None,
        stage: Annotated[str | None, Field(description="Filter by stage name, e.g. Kitchen")] = None,
        branch_id: BranchArg = None,
    ) -> Any:
        """Every labelled box in stock: material, stage, condition, expiry, % left, location."""
        boxes = [_box(q) for q in await api.get("inventory/stock-list/", branch_id=branch_id)]
        if material:
            boxes = [b for b in boxes if material.lower() in (b["material"] or "").lower()]
        if stage:
            boxes = [b for b in boxes if (b["stage"] or "").lower() == stage.lower()]
        return boxes

    @mcp.tool(auth=can("stock", "read"), annotations=READ, tags={"inventory"})
    async def stock_summary(branch_id: BranchArg = None) -> Any:
        """Per raw material: total boxes, partially used, good vs expired, and boxes per stage."""
        return await api.get("inventory/stock-stats/", branch_id=branch_id)

    @mcp.tool(auth=can("stock", "read"), annotations=READ, tags={"inventory"})
    async def expiring_stock(
        within_days: Annotated[int, Field(ge=0, le=60)] = 3, branch_id: BranchArg = None,
    ) -> Any:
        """Boxes that are already expired or expire within `within_days` days, soonest first:
        what to use (or discard) first."""
        now = datetime.now(timezone.utc)
        limit = now + timedelta(days=within_days)
        out = []
        for box in map(_box, await api.get("inventory/stock-list/", branch_id=branch_id)):
            if box["condition"] == "Expired":
                out.append({**box, "status": "expired"})
                continue
            if not box["expiry_at"]:
                continue
            expiry = datetime.fromisoformat(box["expiry_at"].replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= limit:
                out.append({**box, "status": "expired" if expiry < now else "expiring",
                            "days_left": round((expiry - now).total_seconds() / 86400, 1)})
        return sorted(out, key=lambda b: b.get("expiry_at") or "")

    @mcp.tool(auth=can("qr_code", "read"), annotations=READ, tags={"inventory"})
    async def scan_qr_code(qr_id: QrId) -> Any:
        """Look up a QR label: which material it holds, where it is, condition, % left."""
        return _box(await api.get(f"inventory/qrcode/{qr_id}/"))

    @mcp.tool(auth=can("qr_code", "update"), annotations=WRITE, tags={"inventory"})
    async def update_stock_box(
        qr_id: QrId,
        raw_material_id: Annotated[int | None, Field(description="Attach a NEW label to this raw material")] = None,
        stage_id: Annotated[int | None, Field(description="Move the box to this stage (ids: inventory_options)")] = None,
        condition: Condition | None = None,
        expiry_at: Annotated[str | None, Field(description="ISO datetime, e.g. 2026-12-20T00:00")] = None,
        available_percent: Annotated[float | None, Field(ge=0, le=100, description="0 empties and frees the label")] = None,
        location: str | None = None,
        cost: Annotated[int | None, Field(ge=0)] = None,
    ) -> Any:
        """Record what happened to a box: receive it (attach a raw material), move it to
        another stage, mark it expired, or log how much is left. Moves enforce FIFO:
        StockPilot refuses to move a box while an older one of the same material waits."""
        body = {k: v for k, v in {"raw_material": raw_material_id, "stage": stage_id, "condition": condition,
                                   "expiry_at": expiry_at, "available_percent": available_percent,
                                   "location": location, "cost": cost}.items() if v is not None}
        if not body:
            raise ToolError("Nothing to update.")
        return _box(await api.patch(f"inventory/qrcode/{qr_id}/", body))

    @mcp.tool(auth=can("qr_code", "delete"), annotations=DESTRUCTIVE, tags={"inventory"})
    async def release_qr_code(qr_id: QrId) -> Any:
        """Detach a label from its box (the box is used up or thrown away) so it can be reused."""
        await api.delete(f"inventory/qrcode/{qr_id}/")
        return {"released": qr_id}
