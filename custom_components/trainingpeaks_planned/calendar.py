"""Calendar of TrainingPeaks workouts."""

from __future__ import annotations

from datetime import date, datetime

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import Workout
from .coordinator import TrainingPeaksCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the calendar."""
    async_add_entities([TrainingPeaksCalendar(entry.runtime_data, entry)])


def _moment(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return dt_util.start_of_local_day(value)


def _event(workout: Workout) -> CalendarEvent:
    return CalendarEvent(
        summary=workout.summary,
        description=workout.description,
        start=workout.start,
        end=workout.end,
        uid=workout.workout_id,
    )


class TrainingPeaksCalendar(CoordinatorEntity[TrainingPeaksCoordinator], CalendarEntity):
    """Planned and completed workouts, using planned start times."""

    _attr_name = "TrainingPeaks planned"

    def __init__(self, coordinator: TrainingPeaksCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_calendar"

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next timed workout."""
        now = dt_util.now()
        upcoming = sorted(
            (
                w
                for w in self.coordinator.data
                if isinstance(w.start, datetime) and w.end > now
            ),
            key=lambda w: w.start,
        )
        return _event(upcoming[0]) if upcoming else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return workouts overlapping the range (within the polled window)."""
        return [
            _event(w)
            for w in sorted(self.coordinator.data, key=lambda w: _moment(w.start))
            if _moment(w.end) > start_date and _moment(w.start) < end_date
        ]
