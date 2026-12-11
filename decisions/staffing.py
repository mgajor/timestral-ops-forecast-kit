"""Convert one queue's demand quantile to a daily staffing decision."""

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class QueuePlan:
    required_staff: int
    scheduled_capacity: float
    one_extra_shift_capacity: float
    shortfall: float
    shortfall_after_one_shift: float


def plan_queue(
    demand: float, handling_minutes: float, productive_minutes: float, scheduled_staff: int
) -> QueuePlan:
    contacts_per_shift = productive_minutes / handling_minutes
    capacity = scheduled_staff * contacts_per_shift
    revised_capacity = (scheduled_staff + 1) * contacts_per_shift
    return QueuePlan(
        required_staff=ceil(demand * handling_minutes / productive_minutes),
        scheduled_capacity=capacity,
        one_extra_shift_capacity=contacts_per_shift,
        shortfall=max(demand - capacity, 0),
        shortfall_after_one_shift=max(demand - revised_capacity, 0),
    )
