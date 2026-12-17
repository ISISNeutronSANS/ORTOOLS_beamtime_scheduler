from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta, datetime
from enum import Enum, auto
from typing import List, Dict, Set, Optional, Tuple

class AvailabilityType(Enum):
    UNAVAILABLE = auto()
    PREFERRED = auto()


@dataclass(frozen=True)
class Timeslot:
    id: int
    day: date
    start_time: datetime = field(init=False)
    day_of_week: str = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "start_time", datetime.combine(self.day, datetime.min.time()))
        object.__setattr__(self, "day_of_week", self.day.strftime("%A"))

    def __repr__(self):
        return f"Timeslot(id={self.id}, day={self.day}, dow={self.day_of_week})"


@dataclass(frozen=True)
class Instrument:
    id: int
    name: str


@dataclass
class Beamtime:
    id: int
    environment: str
    local_contact: str
    user_group: str
    instrument: Instrument
    duration_days: int = 1
    timeslot: Optional[Timeslot] = None
    is_maintenance: bool = False

    def __post_init__(self):
        if self.user_group in ("Maintenance Day", "Catch up Day"):
            self.is_maintenance = True

    def __repr__(self):
        return (f"Beamtime(id={self.id}, env={self.environment}, "
                f"lc={self.local_contact}, ug={self.user_group}, inst={self.instrument.name}, "
                f"dur={self.duration_days})")


@dataclass(frozen=True)
class Availability:
    user_group: str
    start_date: date
    end_date: date
    availability_type: AvailabilityType

    def __repr__(self):
        return (f"Availability(ug={self.user_group}, start={self.start_date}, "
                f"end={self.end_date}, type={self.availability_type})")


@dataclass
class TimeTable:
    availability_list: List[Availability]
    timeslot_list: List[Timeslot]
    instrument_list: List[Instrument]
    beamtime_list: List[Beamtime]


class ScheduleResult(dict):
    """
    Structured solver result container.
    Inherits from dict for full backward compatibility with sol[bt.id] and sol['objective'].
    """
    def __init__(self, assignments: Dict, objective: float, status: str):
        super().__init__(assignments)
        self["objective"] = objective
        self._objective = objective
        self._status = status
        self._assignments = assignments

    @property
    def objective(self) -> float:
        return self._objective

    @property
    def status(self) -> str:
        return self._status

    @property
    def is_feasible(self) -> bool:
        return self._status in ("OPTIMAL", "FEASIBLE")


def create_availability_list(user_group: str, start_date: date, end_date: date,
                             availability_type: AvailabilityType) -> Availability:
    return Availability(user_group, start_date, end_date, availability_type)
