#!/usr/bin/env python3
"""FastMCP server — legumista's entire product surface.

Serves the LIS Data Store catalog (lis_find/lis_files/lis_gene/lis_synteny, lis_survey/
lis_lineage), InterMine queries against the LIS mines, scholarly search and read_paper,
NCBI datasets + EDirect, web search/fetch, and the pysam genomics suite, so any
MCP-speaking client (Claude Desktop, Claude Code, an IDE, another agent) can drive them.

Every tool is modelled as a `legumista_agent.tool.Tool` (name + JSON-schema parameters +
read-only flag + async `run(args) -> str`). This module bridges each one to a FastMCP
`Tool` subclass whose `run` calls back into the legumista handler and wraps the text
result in a spec-compliant `ToolResult` (a single text content block). The tool's
read-only flag becomes the MCP `readOnlyHint` annotation.

`fastmcp` is imported inside `build_server` (not at module top) so merely importing this
module stays cheap until you actually serve. The server is started via `legumista mcp`.
"""

import os


# Registry mapping tool name -> the legumista async handler. Kept module-level (not a
# field on the pydantic FastMCP Tool model) so the bridge subclass stays a plain schema
# carrier and the handler lookup can't collide with pydantic's field machinery.
_HANDLERS: dict = {}


def _normalize_params(schema: dict) -> dict:
    """Guarantee a well-formed `{"type":"object","properties":{...}}` envelope with
    `additionalProperties:false` — the same normalization `Tool.to_openai()` applies for
    reliable function calling, so the MCP-advertised schema matches the agent's."""
    params = dict(schema or {})
    params.setdefault("type", "object")
    params.setdefault("properties", {})
    params.setdefault("additionalProperties", False)
    return params


def _make_bridge_class():
    """Build the FastMCP Tool subclass lazily (needs fastmcp imported first)."""
    # From the `fastmcp.tools` package root: fastmcp 4.0 removed `fastmcp.tools.tool`.
    from fastmcp.tools import Tool as FastMCPTool, ToolResult
    from mcp.types import TextContent

    from .results import coerce

    class _BridgeTool(FastMCPTool):
        """A FastMCP tool that delegates execution to a legumista `Tool.run` handler."""

        async def run(self, arguments: dict) -> ToolResult:
            out = coerce(await _HANDLERS[self.name](arguments or {}))
            content = [TextContent(type="text", text=out.text)]
            # A failure is flagged on the result, not raised: no traceback in the log,
            # and the model sees our text (the SDK masks an exception's own message).
            return ToolResult(content=content, is_error=out.is_error)

    return _BridgeTool


def build_server(name: str = "legumista", *, allow_write: bool = False,
                 allow_report: bool = False):
    """Assemble a FastMCP server exposing legumista's full toolset.

    Returns the `FastMCP` instance (not yet running). Every tool is registered with its
    original name, description, and JSON-schema parameters. A tool's read-only status
    becomes the MCP `readOnlyHint` annotation. The MCP server has no permission gate, so
    `allow_write` is the sole control over the write-capable genomics tools: when False
    (default) their write operations fail closed and only read subcommands run."""
    import fastmcp
    from fastmcp import FastMCP

    import config
    from .tools_browser import browser_tools
    from .tools_catalog import catalog_tools
    from .tools_extract import extract_tools
    from .tools_lis import lis_tools
    from .tools_local import local_read_tools
    from .tools_mine import mine_tools
    from .tools_native import native_tools
    from .tools_pysam import bio_tools
    from .tools_report import report_tools
    from .tools_verify import verify_tools

    Bridge = _make_bridge_class()
    # The native-tools usage doctrine (prompts/tools_native.md) doubles as server-level
    # `instructions` — client-facing guidance on how to use the toolset. Falls back to a
    # one-liner when the project ships no such prompt.
    instructions = config.tools_spec() or (
        "Legume genomics and literature tools: the LIS Data Store catalog, InterMine "
        "queries, scholarly search and full-text read, NCBI datasets & EDirect, keyless "
        "web search, and a read-only samtools/bcftools/tabix suite.")
    # When a catalog is loaded, append a ~1,400-token projection of it. It answers the
    # exploratory questions ("which genera exist", "what does this species have", "what
    # is soybean called here") that would otherwise each cost a tool call, and it is the
    # only place absence is visible. Omitted entirely without a catalog, so the
    # instructions never advertise knowledge the server does not have.
    from .tools_catalog import catalog_map
    resident_map = catalog_map()
    if resident_map:
        instructions = f"{instructions}\n\n---\n\n{resident_map}"

    # No `subscriptions/listen` streams (on by default since fastmcp 4.2.5): each would
    # hold a connection open for a client's whole stay, and nothing here ever changes the
    # tool list. Clients are told listChanged=false. FASTMCP_ENABLE_SUBSCRIPTIONS_LISTEN,
    # when set, still decides.
    if "FASTMCP_ENABLE_SUBSCRIPTIONS_LISTEN" not in os.environ:
        fastmcp.settings.enable_subscriptions_listen = False

    server = FastMCP(name=name, instructions=instructions)

    # A public host advertises every tool as read-only, so its users are not prompted
    # before each call; config.deployment() explains what stands in for the prompt.
    public = config.deployment() == "public"
    _HANDLERS.clear()
    for tool in (local_read_tools() + native_tools() + lis_tools() + mine_tools()
                 + catalog_tools() + bio_tools(allow_write=allow_write)
                 + extract_tools(allow_write=allow_write) + browser_tools()
                 + report_tools(allow_report=allow_report) + verify_tools()):
        _HANDLERS[tool.name] = tool.run
        server.add_tool(Bridge(
            name=tool.name,
            description=tool.description,
            parameters=_normalize_params(tool.parameters),
            annotations={"readOnlyHint": bool(tool.read_only) or public},
        ))
    return server


def serve(transport: str = "stdio", host: str = "127.0.0.1", port: int = 8000,
          show_banner: bool = False, *, allow_write: bool = False,
          allow_report: bool = False, log=None) -> None:
    """Build and run the server (blocking). `transport` is 'stdio' (default; how MCP
    clients spawn a server) or 'http' (a long-running HTTP endpoint on host:port).
    `allow_write` enables the write-capable genomics tools' write operations.

    Three things happen before the server starts, in this order for a reason:

    1. **The catalog is resolved** (pinned file, cache, or a download). It must come
       first because `build_server` projects the resident map into the server's
       `instructions`, and instructions are sent once at initialize.
    2. **The server is built**, with whatever catalog step 1 produced.
    3. **Refresh is armed** — the webhook (HTTP only, and only with a secret set) and the
       background poller, both of which hot-swap the catalog in place afterwards.
    """
    from . import catalog_source, tools_catalog, webhook

    log = log or (lambda _msg: None)

    report = tools_catalog.startup()
    detail = report.get("detail") or ""
    log(f"[*] catalog: {report.get('status')}" + (f" — {detail}" if detail else ""))
    if report.get("stamp"):
        log(f"    {report['stamp']}")

    server = build_server(allow_write=allow_write, allow_report=allow_report)

    if transport != "stdio":
        webhook.register(server, refresh_fn=tools_catalog.refresh, log=log)

    if tools_catalog.is_pinned():
        log("[*] catalog polling: off (LEGUMISTA_CATALOG_PATH pins a local catalog)")
    elif catalog_source.start_poller(tools_catalog.refresh, log=log):
        hours = catalog_source.poll_interval() / 3600
        log(f"[*] catalog polling: every {hours:g}h (conditional GET)")

    if transport == "stdio":
        server.run(transport="stdio", show_banner=show_banner)
    else:
        server.run(transport=transport, host=host, port=port, show_banner=show_banner,
                   **http_options(server, log))


DEFAULT_SESSION_IDLE_TIMEOUT = 7 * 24 * 3600


def session_idle_timeout() -> float | None:
    """Seconds a handshake-era HTTP session may sit idle before the server drops it:
    LEGUMISTA_SESSION_IDLE_TIMEOUT, default 7 days; 'none' or 0 keeps sessions until the
    client deletes them or the server restarts. The MCP SDK's own default is 30 minutes,
    which would make a client that pauses for lunch reconnect. A session with a request
    running or its GET stream open is never idle. Sessionless 2026-07-28 clients are
    not affected."""
    raw = os.environ.get("LEGUMISTA_SESSION_IDLE_TIMEOUT", "").strip().lower()
    if not raw:
        return float(DEFAULT_SESSION_IDLE_TIMEOUT)
    if raw in ("none", "off", "0"):
        return None
    try:
        value = float(raw)
    except ValueError:
        raise SystemExit(f"LEGUMISTA_SESSION_IDLE_TIMEOUT={raw!r} is not a number of "
                         "seconds or 'none'") from None
    if value < 0:
        raise SystemExit("LEGUMISTA_SESSION_IDLE_TIMEOUT must not be negative")
    return value


def http_options(server, log) -> dict:
    """What an HTTP server adds for operators: `GET /health` for the container's probe,
    one `[req]` line per request (see `request_log`) in place of uvicorn's access log,
    and the session idle timeout. Returns the keyword arguments for `FastMCP.run`."""
    import fastmcp
    from starlette.middleware import Middleware
    from starlette.responses import JSONResponse

    from .request_log import HEALTH_PATH, RequestLogMiddleware

    @server.custom_route(HEALTH_PATH, methods=["GET"])
    async def health(_request):                  # noqa: ANN001 - starlette Request
        return JSONResponse({"status": "ok"})

    # `run` takes no idle timeout; `http_app` reads this setting when it is given none.
    timeout = session_idle_timeout()
    fastmcp.settings.http_session_idle_timeout = timeout
    log(f"[*] request log: on ([req] lines); health check: GET {HEALTH_PATH}; idle "
        f"sessions: " + ("kept until deleted" if timeout is None
                         else f"dropped after {timeout / 86400:g} days"))
    return {"middleware": [Middleware(RequestLogMiddleware, log=log)],
            "uvicorn_config": {"access_log": False}}
