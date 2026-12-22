import sys
from mcp.server.fastmcp import FastMCP
from review_services import make
from context_tools import sample, read_python, resolve_calls, definition


def get_pull_request(pr: str) -> dict:
    """Load a fixed demonstration or a GitHub pull request."""
    if pr in ("rag-demo","rag-clean"):
        return sample(pr)
    from server import get_pull_request as fetch
    return fetch(pr)


if __name__=="__main__":
    role = sys.argv[1]
    if role in ("github","context"):
        app = FastMCP(role)
        for tool in ((get_pull_request,read_python) if role=="github" else (resolve_calls,definition)):
            app.tool()(tool)
    else:
        app = make(role)
    app.run(transport="stdio")
