"""Discover allowed tools and route calls by server and tool name."""
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

EXPECTED = {"context":{"resolve_calls","definition"}, "github":{"get_pull_request","read_python"}, "python":{"review_python","check_extrema"},
            "report":{"consolidate"}}


@asynccontextmanager
async def connect():
    routes = {}
    async with AsyncExitStack() as stack:
        for role, expected in EXPECTED.items():
            params = StdioServerParameters(command=sys.executable,
                args=[str(Path(__file__).with_name("rag_services.py")),role],
                env={"GITHUB_TOKEN":os.getenv("GITHUB_TOKEN","")} if role=="github" else {})
            streams = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(*streams))
            await session.initialize()
            found = {tool.name for tool in (await session.list_tools()).tools}
            if found != expected:
                raise RuntimeError(f"Unexpected tools from {role}: {found}")
            print(role, sorted(found))
            for name in found:
                routes[role+"."+name] = session

        async def call(key, **kwargs):
            result = await routes[key].call_tool(key.split(".",1)[1], kwargs)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            return result.structuredContent or json.loads(result.content[0].text)
        yield call
