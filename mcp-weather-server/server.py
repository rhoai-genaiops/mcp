#!/usr/bin/env python3
"""
Weather MCP Server (FastMCP).

Python port of the weather MCP server used in the course, with one tool,
`getforecast`, backed by the US National Weather Service API (US locations only).

Transports (MCP_TRANSPORT):
  stdio            local use
  sse              SSE on /sse
  streamable-http  Streamable HTTP on /mcp
  both (default)   /mcp for MCP Gateway and /sse for direct clients (e.g. the RHOAI Playground)
"""
import logging
import os

import aiohttp
from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("weather-mcp-server")

MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "both")
MCP_PORT = int(os.getenv("MCP_PORT", "8080"))
MCP_HOST = os.getenv("MCP_HOST", "0.0.0.0")
NWS_API_BASE = os.getenv("NWS_API_BASE", "https://api.weather.gov")
USER_AGENT = "weather-app/1.0"

mcp = FastMCP("weather")


async def nws_request(url: str):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/geo+json"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status != 200:
                    logger.warning("NWS request %s returned HTTP %s", url, response.status)
                    return None
                return await response.json(content_type=None)
    except Exception as e:
        logger.error("Error making NWS request: %s", e)
        return None


@mcp.tool()
async def getforecast(latitude: str, longitude: str) -> str:
    """Get real time weather forecast for a location

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    points = await nws_request(f"{NWS_API_BASE}/points/{float(latitude):.4f},{float(longitude):.4f}")
    if not points:
        return (f"Failed to retrieve grid point data for coordinates: {latitude}, {longitude}. "
                "This location may not be supported by the NWS API (only US locations are supported).")
    forecast_url = (points.get("properties") or {}).get("forecast")
    if not forecast_url:
        return "Failed to get forecast URL from grid point data"
    forecast = await nws_request(forecast_url)
    if not forecast:
        return "Failed to retrieve forecast data"
    periods = (forecast.get("properties") or {}).get("periods") or []
    if not periods:
        return "No forecast periods available"
    lines = []
    for p in periods:
        lines += [
            f"{p.get('name') or 'Unknown'}:",
            f"Temperature: {p.get('temperature', 'Unknown')}°{p.get('temperatureUnit') or 'F'}",
            f"Wind: {p.get('windSpeed') or 'Unknown'} {p.get('windDirection') or ''}",
            p.get("shortForecast") or "No forecast available",
            "---",
        ]
    return f"Forecast for {latitude}, {longitude}:\n\n" + "\n".join(lines)


if __name__ == "__main__":
    transport = MCP_TRANSPORT.lower()
    logger.info("🌦️ Starting Weather MCP Server, transport: %s", transport)
    if transport == "sse":
        mcp.run(transport="sse", host=MCP_HOST, port=MCP_PORT)
    elif transport in ("http", "streamable-http"):
        mcp.run(transport="streamable-http", host=MCP_HOST, port=MCP_PORT)
    elif transport == "both":
        import uvicorn
        from starlette.applications import Starlette

        http_app = mcp.http_app(path="/mcp", transport="streamable-http")
        sse_app = mcp.http_app(path="/sse", transport="sse")
        app = Starlette(routes=[*http_app.routes, *sse_app.routes], lifespan=http_app.lifespan)
        logger.info("Serving Streamable HTTP on /mcp and SSE on /sse at %s:%s", MCP_HOST, MCP_PORT)
        uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)
    else:
        mcp.run(transport="stdio")
