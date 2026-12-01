"""Service profile of the same four-tool MCP server."""
import logging

from service import provider
from shared import llm_client


def main():
    logging.disable(logging.CRITICAL)
    llm_client.call_gemini = provider.call_gemini
    from architecture.mcp_modular_agent.mcp_server import main as serve

    serve()


if __name__ == "__main__":
    main()
