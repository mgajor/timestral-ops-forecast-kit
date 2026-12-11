"""Run a local MCP server: python -m integrations.mcp_server."""

import json
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from service.contracts import ForecastError, ForecastRequest, invalid_request
from service.engine import ForecastEngine
from service.workflow import explain_forecast as explain, revops_demo, run_forecast, support_demo

mcp = FastMCP("timestral-forecast")
engine = ForecastEngine()


def _result(operation, *args) -> CallToolResult:
    failed = False
    try:
        output = operation(*args)
    except ForecastError as error:
        failed, output = True, error.payload()
    except ValidationError as error:
        failed, output = True, invalid_request(error).payload()
    return CallToolResult(isError=failed, structuredContent=output,
                          content=[TextContent(type="text", text=json.dumps(output))])


def _custom(payload: dict[str, Any]) -> dict:
    return run_forecast(engine, ForecastRequest.model_validate(payload))


@mcp.tool()
def forecast_support_volume(horizon: Literal[7, 14] = 7) -> CallToolResult:
    """Synthetic Tuesday release; return daily support bands, staffing advice, and review warnings."""
    return _result(support_demo, engine, horizon)


@mcp.tool()
def forecast_revops(horizon: Literal[7, 14] = 14) -> CallToolResult:
    """Compare shipping Tuesday with delaying a week in the synthetic RevOps scenario."""
    return _result(revops_demo, engine, horizon)


@mcp.tool()
def forecast(payload: dict[str, Any]) -> CallToolResult:
    """Forecast dated custom context using the same ForecastRequest JSON as POST /forecast.

    Context layout: T, B×T, or B×V×T. Supply daily dates through as_of, horizon,
    past_covariates through the origin, and known_covariates through the horizon.
    Use JSON null for missing observations. See the HTTP API schema for optional staffing and review fields.
    """
    return _result(_custom, payload)


@mcp.tool()
def explain_forecast(result: dict[str, Any]) -> CallToolResult:
    """Explain a prior tool result, including its forecast assumptions, decision status, and warnings."""
    return _result(explain, result)


if __name__ == "__main__":
    mcp.run(transport="stdio")
