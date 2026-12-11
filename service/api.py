"""Local HTTP transport for the forecasting workflow."""

from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from service.contracts import ErrorResponse, ForecastError, ForecastRequest, invalid_request
from service.engine import ForecastEngine
from service.workflow import revops_demo, run_forecast, support_demo


def create_app(engine: ForecastEngine | None = None) -> FastAPI:
    app = FastAPI(title="Timestral Ops Forecasting Kit", responses={422: {"model": ErrorResponse}})
    forecaster = engine if engine is not None else ForecastEngine()

    @app.exception_handler(ForecastError)
    async def forecast_error(_: Request, error: ForecastError) -> JSONResponse:
        return JSONResponse(error.payload(), status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        failure = invalid_request(error)
        return JSONResponse(failure.payload(), status_code=failure.status)

    @app.get("/health")
    def health() -> dict:
        return forecaster.health()

    @app.get("/model-info")
    def model_info() -> dict:
        return forecaster.info()

    @app.post("/forecast")
    def forecast(request: ForecastRequest) -> dict:
        return run_forecast(forecaster, request)

    @app.get("/demo/support")
    def demo_support(horizon: Literal["7", "14"] = "7") -> dict:
        return support_demo(forecaster, int(horizon))

    @app.get("/demo/revops")
    def demo_revops(horizon: Literal["7", "14"] = "14") -> dict:
        return revops_demo(forecaster, int(horizon))

    return app


app = create_app()
