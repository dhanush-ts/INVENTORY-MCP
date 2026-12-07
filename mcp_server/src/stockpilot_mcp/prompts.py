"""Reusable prompt templates. Clients show these as slash-commands / quick actions.
Like tools, each prompt is shown only to roles that can run the steps it needs."""

from .session import EMPLOYEE, can


def register(mcp) -> None:
    @mcp.prompt(auth=[can("stock", "read"), can("branch_schedule", "read")], tags={"operations"})
    def morning_briefing() -> str:
        """Start-of-day briefing: stock risks, machines, today's roster, staffing gaps."""
        return (
            "Prepare my StockPilot morning briefing for today. Use the tools: whoami; "
            "stock_summary and expiring_stock (within 2 days); abnormal_machine_readings; "
            "get_roster for today; missed_punches for today; pending_cancellation_requests. "
            "Write it as: 1) Stock to use first or reorder, 2) Machines needing attention, "
            "3) Today's shifts with any understaffed roles, 4) Decisions waiting for me. "
            "Keep it short and actionable."
        )

    @mcp.prompt(auth=[can("prediction", "read"), can("stock", "read")], tags={"forecasts"})
    def weekly_purchase_plan(days: int = 7) -> str:
        """A purchase order for the coming week from the sales forecast and current stock."""
        return (
            f"Build a purchase plan for the next {days} days. Call forecast_sales and "
            f"forecast_purchase_order with days={days}, then stock_summary and expiring_stock. "
            "Give a table of raw materials with packs to order (required_boxes), why "
            "(forecast demand vs. stock), and flag anything expiring that should be used first. "
            "End with the top 3 dishes expected to sell most."
        )

    @mcp.prompt(auth=[can("branch_schedule", "create"), can("branch_schedule", "read")], tags={"scheduling"})
    def plan_next_week_roster() -> str:
        """Auto-build next week's rosters and report gaps and labour cost."""
        return (
            "Plan next week's staffing. For each day of next week (Monday to Sunday): call "
            "get_roster; if it is empty, call generate_roster. Then summarise per day: shifts, "
            "understaffed roles and estimated cost, and the week's total labour cost. For each "
            "gap, suggest people with find_available_staff, or offer to post_open_shift. "
            "Don't change existing rosters without asking me."
        )

    @mcp.prompt(auth=[can("employee_schedule", "read"), EMPLOYEE], tags={"me"})
    def my_week() -> str:
        """My shifts, earnings and open shifts I could pick up."""
        return (
            "Show my week at StockPilot: call my_shifts (next 7 days), my_earnings and "
            "list_open_shifts. List my shifts by day, my hours and pay so far this week, and "
            "open shifts I'm eligible for. Ask before claiming any."
        )
