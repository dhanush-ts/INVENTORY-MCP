"""Entry point:  uv run stockpilot-mcp   (or  python -m stockpilot_mcp)"""

import logging

from .config import get_settings
from .server import create_server


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    mcp = create_server(settings)
    # Streamable HTTP is the transport every modern MCP client speaks
    # (Claude Code/Desktop/web, ChatGPT connectors, Cursor, VS Code, ...).
    mcp.run(transport="http", host=settings.host, port=settings.port, path="/mcp")


def main_stdio() -> None:
    """Local mode for Claude Desktop: speaks MCP over stdin/stdout.
    Logs go to stderr (stdout is the protocol channel)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    mcp = create_server(get_settings(), local=True)
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    import sys

    main_stdio() if "--stdio" in sys.argv else main()
