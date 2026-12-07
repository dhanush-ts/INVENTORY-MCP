"""All StockPilot tools. Each declares the (feature, action) of the RBAC matrix it
needs, so every user's AI sees exactly the tools their role allows."""

from . import account, files, inventory, machines, orders, scheduling, workforce

MODULES = [account, inventory, machines, workforce, scheduling, orders, files]


def register_all(mcp, svc, api) -> None:
    for module in MODULES:
        module.register(mcp, svc, api)
