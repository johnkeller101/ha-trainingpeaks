"""Polls TrainingPeaks."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import TrainingPeaksAuthError, TrainingPeaksClient, TrainingPeaksError, Workout
from .const import CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES, DOMAIN

_LOGGER = logging.getLogger(__name__)


class TrainingPeaksCoordinator(DataUpdateCoordinator[list[Workout]]):
    """Fetches yesterday through two weeks ahead."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: TrainingPeaksClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                minutes=entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)
            ),
        )
        self.client = client

    async def _async_update_data(self) -> list[Workout]:
        today = dt_util.now().date()
        try:
            return await self.client.workouts(
                today - timedelta(days=1),
                today + timedelta(days=14),
                dt_util.get_default_time_zone(),
            )
        except TrainingPeaksAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from None
        except TrainingPeaksError as err:
            raise UpdateFailed(str(err)) from None
