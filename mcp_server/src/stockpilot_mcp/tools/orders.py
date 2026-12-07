"""Menu, orders (which consume stock FIFO), sales history and ARIMA forecasts."""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Any

from pydantic import BaseModel, Field

from ..session import Api, Services, can
from ._common import DESTRUCTIVE, READ, WRITE, BranchArg, OptionalDate, iso_date
from ._files import SPREADSHEETS, Base64Content, FileName, FilePath, read_upload


class Ingredient(BaseModel):
    raw_material_id: int
    usage: Annotated[int, Field(gt=0, description="Amount per portion, in the material's usage unit")]


class OrderLine(BaseModel):
    menu_item_id: int
    quantity: Annotated[int, Field(gt=0, le=200)] = 1
    excluded_ingredient_ids: list[int] = Field(default_factory=list,
                                               description="Ingredient ids to leave out, e.g. no onions")


def register(mcp, svc: Services, api: Api) -> None:
    @mcp.tool(auth=can("menu_item", "read"), annotations=READ, tags={"orders"})
    async def list_menu(branch_id: BranchArg = None) -> Any:
        """The branch's menu: price, ingredients, and whether each dish can be made right
        now from stock in the Kitchen stage."""
        return await api.get("order/menu-item/", branch_id=branch_id)

    @mcp.tool(auth=can("menu_item", "create"), annotations=WRITE, tags={"orders"})
    async def add_menu_item(name: str, price: Annotated[float, Field(gt=0)], ingredients: list[Ingredient],
                            branch_id: BranchArg = None) -> Any:
        """Add a dish with its recipe (raw material ids from list_raw_materials)."""
        body = {"name": name, "price": price,
                "ingredients": [{"raw_material": i.raw_material_id, "usage": i.usage} for i in ingredients]}
        return await api.post("order/menu-item/", body, branch_id=branch_id)

    @mcp.tool(auth=can("menu_item", "delete"), annotations=DESTRUCTIVE, tags={"orders"})
    async def remove_menu_item(menu_item_id: int) -> Any:
        """Take a dish off the menu (order history keeps it)."""
        await api.delete(f"order/menu-item/{menu_item_id}/")
        return {"removed": menu_item_id}

    @mcp.tool(auth=can("menu_item_excel", "create"), annotations=WRITE, tags={"orders", "files"})
    async def import_menu_from_excel(
        file_path: FilePath = None, content_base64: Base64Content = None, filename: FileName = None,
        branch_id: BranchArg = None,
    ) -> Any:
        """Bulk-add dishes from a spreadsheet (.xlsx/.xls, max 5 MB, 500 rows).
        Column A = name, B = price, C onwards = "<raw material name> - <usage>"."""
        up = read_upload(local=svc.local, allowed=SPREADSHEETS, file_path=file_path,
                         content_base64=content_base64, filename=filename)
        created = await api.post("order/menu-item-excel/", files=up.as_httpx("file"), branch_id=branch_id)
        return {"uploaded": up.summary(), "menu_items": created}

    @mcp.tool(auth=can("customer_order", "create"), annotations=WRITE, tags={"orders"})
    async def place_order(items: list[OrderLine]) -> Any:
        """Ring up a customer order. Ingredients are deducted from Kitchen stock, oldest
        box first. The whole order fails (nothing deducted) if any dish runs out."""
        body = [{"id": i.menu_item_id, "quantity": i.quantity,
                 "excluded_ingredients": i.excluded_ingredient_ids} for i in items]
        return await api.post("order/customer-order/", body)

    @mcp.tool(auth=can("order_history", "read"), annotations=READ, tags={"orders"})
    async def order_history(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """Every order of a day, with items and totals."""
        return await api.get(f"order/history/{iso_date(day)}/", branch_id=branch_id)

    @mcp.tool(auth=can("order_history", "read"), annotations=READ, tags={"orders"})
    async def sales_summary(day: OptionalDate = None, branch_id: BranchArg = None) -> Any:
        """One day's sales at a glance: orders, revenue, average ticket, best sellers."""
        orders = await api.get(f"order/history/{iso_date(day)}/", branch_id=branch_id)
        units, revenue = Counter(), Counter()
        for order in orders:
            for line in order["order_items"]:
                units[line["menu_item"]] += line["quantity"]
                revenue[line["menu_item"]] += float(line["total_price"])
        total = sum(float(o["total_cost"]) for o in orders)
        return {"date": iso_date(day), "orders": len(orders), "revenue": round(total, 2),
                "average_ticket": round(total / len(orders), 2) if orders else 0,
                "best_sellers": [{"item": k, "units": v, "revenue": round(revenue[k], 2)}
                                 for k, v in units.most_common(5)]}

    @mcp.tool(auth=can("prediction", "read"), annotations=READ, tags={"forecasts"})
    async def forecast_sales(days: Annotated[int, Field(ge=1, le=30)] = 7, branch_id: BranchArg = None) -> Any:
        """Forecast daily sales of each dish for the next `days` days (ARIMA on order history)."""
        return await api.get("order/prediction/sales/", params={"days": days}, branch_id=branch_id)

    @mcp.tool(auth=can("prediction", "read"), annotations=READ, tags={"forecasts"})
    async def forecast_purchase_order(days: Annotated[int, Field(ge=1, le=30)] = 7,
                                      branch_id: BranchArg = None) -> Any:
        """What to buy for the next `days` days: forecast demand turned into raw material
        packs (+5% buffer), minus what is already in stock. `required_boxes` is the order."""
        return await api.get("order/prediction/order/", params={"days": days}, branch_id=branch_id)
