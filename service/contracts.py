"""Validation and error contract shared by HTTP and MCP."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated

import numpy as np
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from data.schema import CHANNELS, SUPPORT_TARGETS

CONTEXT_LIMIT = 32_768
MAX_HORIZON = 2_048
QUANTILES = (0.01, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50,
             0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.99)

Sample = StrictFloat | None
Matrix = list[Sample] | list[list[Sample]] | list[list[list[Sample]]]


class ForecastError(Exception):
    def __init__(self, code: str, message: str, action: str, status: int = 422):
        super().__init__(message)
        self.code, self.action, self.status = code, action, status

    def payload(self) -> dict:
        return {"error": {"code": self.code, "message": str(self), "action": self.action}}


def invalid_request(error) -> ForecastError:
    details = error.errors()
    location = next((entry["loc"] for entry in details if entry["loc"]), ())
    field = next((name for name in location if name in ForecastRequest.model_fields or name == "horizon"), None)
    message = "Request does not match the forecast schema."
    if field:
        message = f"Invalid forecast field: {field}."
    return ForecastError("invalid_request", message, "Check the field types and ranges in the request schema.")


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ErrorDetail(Contract):
    code: str
    message: str
    action: str


class ErrorResponse(Contract):
    error: ErrorDetail


class StaffingOptions(Contract):
    planning_quantile: float = 0.80
    productive_minutes_per_shift: Annotated[float, Field(gt=0, le=1440)]
    handling_minutes: dict[str, Annotated[float, Field(gt=0, le=1440)]]
    scheduled_staff: dict[str, Annotated[StrictInt, Field(ge=0)]]

    @model_validator(mode="after")
    def match_queues(self):
        if self.planning_quantile not in QUANTILES:
            raise ValueError("planning_quantile must be a Timestral quantile level")
        if self.handling_minutes.keys() != set(CHANNELS) or self.scheduled_staff.keys() != set(CHANNELS):
            raise ValueError("staffing maps must name tickets, chats, and calls")
        return self


class Telemetry(Contract):
    observed_at: AwareDatetime
    published_at: AwareDatetime
    error_rate: Annotated[float, Field(ge=0, le=1)]

    @model_validator(mode="after")
    def publish_after_observation(self):
        if self.published_at < self.observed_at:
            raise ValueError("telemetry cannot be published before it was observed")
        return self


class ReviewSignals(Contract):
    major_rollout_dates: list[date] = Field(default_factory=list)
    telemetry: Telemetry | None = None
    check_closed_volume: bool = False


class ForecastRequest(Contract):
    as_of: date
    issued_at: AwareDatetime | None = None
    dates: Annotated[list[date], Field(min_length=1)]
    context: Matrix
    horizon: Annotated[StrictInt, Field(ge=1, le=MAX_HORIZON)]
    past_covariates: Matrix | None = None
    known_covariates: Matrix | None = None
    target_names: list[Annotated[str, Field(min_length=1, max_length=80)]] | None = None
    scenario: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    signals: ReviewSignals | None = None
    staffing: StaffingOptions | None = None

    @model_validator(mode="after")
    def issuance_timezone(self):
        if self.issued_at is not None and self.issued_at.astimezone(timezone.utc).date() != self.as_of:
            raise ValueError("issued_at must fall on as_of in UTC")
        return self

    def arrays(self) -> tuple[np.ndarray, np.ndarray | None, np.ndarray | None]:
        """Normalize T/B×T/B×V×T to B×V×T, independently for each input."""
        context = _matrix(self.context)
        batches, variates, length = context.shape
        past = _matrix(self.past_covariates) if self.past_covariates is not None else None
        known = _matrix(self.known_covariates) if self.known_covariates is not None else None
        if len(self.dates) != length or self.dates[-1] > self.as_of or any(
            right - left != timedelta(days=1) for left, right in zip(self.dates, self.dates[1:])
        ):
            raise ValueError("dates must be contiguous UTC days, match context, and end no later than as_of")
        if past is not None and (past.shape[0] != batches or past.shape[-1] != length):
            raise ValueError("past_covariates must align with the batch and context dates")
        if known is not None and (known.shape[0] != batches or known.shape[-1] != length + self.horizon):
            raise ValueError("known_covariates must align with context dates plus the forecast horizon")
        if self.issued_at is not None and self.issued_at < datetime.combine(self.as_of, time.max, timezone.utc):
            if np.isfinite(context[..., -1]).any() or (past is not None and np.isfinite(past[..., -1]).any()):
                raise ValueError("Use null for the origin day's daily observations before UTC close.")
        if self.target_names is not None and (len(self.target_names) != variates or len(set(self.target_names)) != variates):
            raise ValueError("target_names must uniquely name each variate in order")
        if self.staffing is not None and (batches != 1 or tuple(self.target_names or ()) != SUPPORT_TARGETS
                                          or (context < 0).any()):
            raise ValueError("staffing requires one batch of nonnegative tickets_total, chats_total, calls_total")
        if self.signals is not None and self.signals.check_closed_volume and (
            batches != 1 or tuple(self.target_names or ()) != SUPPORT_TARGETS
        ):
            raise ValueError("closed-volume review requires one batch of the three named support queues")
        if (date.max - self.as_of).days < self.horizon:
            raise ValueError("forecast dates exceed the supported date range")
        return context, past, known


def _matrix(values: Matrix) -> np.ndarray:
    with np.errstate(over="ignore"):
        array = np.asarray(values, dtype=np.float32)
    if array.ndim not in (1, 2, 3) or not array.size or np.isinf(array).any():
        raise ValueError("numeric inputs must be nonempty rectangular arrays of finite numbers or null")
    if array.ndim == 1:
        return array[None, None, :]
    return array[:, None, :] if array.ndim == 2 else array
