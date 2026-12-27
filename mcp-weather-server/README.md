# Weather MCP Server

Python (FastMCP) port of the course's weather MCP server. One tool, `getforecast(latitude, longitude)`,
backed by the US National Weather Service API (US locations only).

It serves **Streamable HTTP on `/mcp`** (what MCP Gateway federates) and **SSE on `/sse`** (direct clients,
e.g. the RHOAI Gen AI Playground) from one process (`MCP_TRANSPORT=both`, the default). Port `8080`.

```bash
podman build -t quay.io/rhoai-genaiops/mcp-weather:<tag> .
```
