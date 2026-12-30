"""Read-only client for the private TrainingPeaks web API.

No Home Assistant imports, so it can be tested on its own.
Credentials are never logged or put in error messages.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from typing import Any

import aiohttp

API_BASE = "https://tpapi.trainingpeaks.com"
COOKIE_NAME = "Production_tpAuth"
TIMEOUT = aiohttp.ClientTimeout(total=30)

SPORTS = {
    1: "Swim", 2: "Bike", 3: "Run", 4: "Brick", 5: "Crosstrain", 6: "Race",
    7: "Day Off", 8: "MTB", 9: "Strength", 10: "Custom", 11: "XC Ski",
    12: "Rowing", 13: "Walk", 100: "Other",
}


class TrainingPeaksError(Exception):
    """TrainingPeaks could not be reached or gave an unexpected answer."""


class TrainingPeaksAuthError(TrainingPeaksError):
    """The sign-in cookie was rejected."""


@dataclass(frozen=True)
class Workout:
    """One workout. start/end are dates when no start time is planned."""

    workout_id: str
    summary: str
    description: str
    start: date | datetime
    end: date | datetime


def clean_cookie(value: str) -> str:
    """Accept the bare cookie value or 'Production_tpAuth=value;'."""
    value = value.strip().strip('"').strip("'")
    if f"{COOKIE_NAME}=" in value:
        value = value.split(f"{COOKIE_NAME}=", 1)[1]
    return value.split(";", 1)[0].strip()


def to_workout(raw: dict[str, Any], tz: tzinfo) -> Workout | None:
    """Convert one API record. Planned start times are athlete-local time."""
    start_text = raw.get("startTimePlanned")
    day_text = raw.get("workoutDay")
    if not (start_text or day_text):
        return None
    sport = SPORTS.get(raw.get("workoutTypeValueId"), "Other")
    summary = f"{sport}: {raw.get('title') or 'Workout'}"
    description = "\n".join(
        str(text) for text in (raw.get("description"), raw.get("coachComments")) if text
    )
    if start_text:
        start = datetime.fromisoformat(start_text)
        if start.tzinfo is None:
            start = start.replace(tzinfo=tz)
        hours = raw.get("totalTimePlanned") or raw.get("totalTime") or 1
        end: date | datetime = start + timedelta(hours=float(hours))
    else:
        start = date.fromisoformat(day_text[:10])
        end = start + timedelta(days=1)
    return Workout(str(raw.get("workoutId")), summary, description, start, end)


class TrainingPeaksClient:
    """Signs in with the web cookie and reads workouts."""

    def __init__(self, session: aiohttp.ClientSession, cookie: str) -> None:
        self._session = session
        self._cookie = clean_cookie(cookie)
        self._token: str | None = None
        self._token_expires = 0.0
        self._athlete_id: int | None = None

    async def _get(self, path: str, headers: dict[str, str]) -> Any:
        try:
            async with self._session.get(
                f"{API_BASE}{path}",
                headers={"Accept": "application/json", **headers},
                timeout=TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status in (401, 403):
                    self._token = None
                    raise TrainingPeaksAuthError("TrainingPeaks rejected the sign-in")
                if response.status != 200:
                    raise TrainingPeaksError(f"TrainingPeaks returned {response.status}")
                return await response.json(content_type=None)
        except TrainingPeaksError:
            raise
        except Exception as err:
            raise TrainingPeaksError(
                f"TrainingPeaks request failed ({type(err).__name__})"
            ) from None

    async def _auth_headers(self) -> dict[str, str]:
        if self._token is None or time.monotonic() > self._token_expires - 60:
            data = await self._get(
                "/users/v3/token", {"Cookie": f"{COOKIE_NAME}={self._cookie}"}
            )
            token = (data or {}).get("token") or {}
            if not data or not data.get("success") or not token.get("access_token"):
                raise TrainingPeaksAuthError("TrainingPeaks did not accept the cookie")
            self._token = token["access_token"]
            self._token_expires = time.monotonic() + token.get("expires_in", 3600)
        return {"Authorization": f"Bearer {self._token}"}

    async def athlete_id(self) -> int:
        """Return the signed-in athlete's ID."""
        if self._athlete_id is None:
            data = await self._get("/users/v3/user", await self._auth_headers())
            user = data.get("user", data)
            athletes = user.get("athletes") or []
            email = (user.get("email") or "").lower()
            own = [a for a in athletes if (a.get("email") or "").lower() == email]
            chosen = (own or athletes)[0].get("athleteId") if athletes else None
            self._athlete_id = chosen or user.get("personId")
            if not self._athlete_id:
                raise TrainingPeaksError("No athlete found for this account")
        return self._athlete_id

    async def workouts(self, first: date, last: date, tz: tzinfo) -> list[Workout]:
        """Return the workouts from first to last day, inclusive."""
        athlete = await self.athlete_id()
        data = await self._get(
            f"/fitness/v6/athletes/{athlete}/workouts/{first}/{last}",
            await self._auth_headers(),
        )
        return [w for raw in data or [] if (w := to_workout(raw, tz))]
