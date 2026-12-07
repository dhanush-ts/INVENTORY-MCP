"""Exports (CSV) and media downloads."""

from __future__ import annotations

import csv
import io
from typing import Annotated, Any

from pydantic import Field

from ..session import SIGNED_IN, Api, Services, can
from ._common import READ, BranchArg, OptionalDate, iso_date
from ._files import backend_media_path, deliver
from .scheduling import _roster


def _csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")  # BOM: Excel opens it with the right encoding


def register(mcp, svc: Services, api: Api) -> None:
    @mcp.tool(auth=can("order_history", "read"), annotations=READ, tags={"files", "orders"})
    async def export_orders_csv(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """Export a day's orders as a CSV (one row per dish line) for accounting or Excel.
        Local mode saves it to the Downloads/StockPilot folder."""
        day = iso_date(day)
        orders = await api.get(f"order/history/{day}/", branch_id=branch_id)
        rows = [{"order_id": o["id"], "ordered_at": o["ordered_at"], "item": line["menu_item"],
                 "quantity": line["quantity"], "line_total": line["total_price"], "order_total": o["total_cost"]}
                for o in orders for line in o["order_items"]]
        return deliver(_csv(rows), f"orders-{day}.csv", "text/csv", local=svc.local, download_dir=svc.download_dir)

    @mcp.tool(auth=can("branch_schedule", "read"), annotations=READ, tags={"files", "scheduling"})
    async def export_roster_csv(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """Export a day's roster as a CSV to print or share with the team."""
        day = iso_date(day)
        roster = _roster(await api.get(f"schedule/branch-schedule/{day}/", branch_id=branch_id))
        rows = [{"date": day, "shift": s["shift"]["name"], "start": s["shift"]["start"], "end": s["shift"]["end"],
                 "role": role, "name": p["name"], "hours_this_week": p["hours_this_week"], "est_pay": p["pay"]}
                for s in roster for role, people in s["staff"].items() for p in people]
        return deliver(_csv(rows), f"roster-{day}.csv", "text/csv", local=svc.local, download_dir=svc.download_dir)

    @mcp.tool(auth=SIGNED_IN, annotations=READ, tags={"files"})
    async def download_media(url: Annotated[str, Field(
            description="A /media/... link returned by another StockPilot tool (photos, logos)")]) -> Any:
        """Download a StockPilot image (branch photo, profile photo, restaurant logo).
        Only links on the StockPilot server are fetched."""
        full = backend_media_path(url, svc.backend_url)
        data, mime = await api.get_bytes(full)
        return deliver(data, full.rsplit("/", 1)[-1], mime, local=svc.local, download_dir=svc.download_dir)
