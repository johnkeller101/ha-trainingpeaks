# TrainingPeaks Planned Workouts for Home Assistant

Adds `calendar.trainingpeaks_planned`, read straight from TrainingPeaks,
including planned start times. It checks every 15 minutes by default; change
that under the integration's **Configure** button (1 to 1440 minutes). The calendar feed TrainingPeaks
publishes can lag by an hour or more.

**Unofficial.** It uses the private web API behind app.trainingpeaks.com, which
can change without notice. Not affiliated with TrainingPeaks.

## Install

1. Add this repository as a custom repository (type: Integration) and download it.
2. Restart Home Assistant.
3. Add the integration **TrainingPeaks Planned Workouts**.
4. Paste the value of the `Production_tpAuth` cookie from a signed-in browser.

The cookie is stored only in your Home Assistant configuration. Treat it like a
password. When it expires, Home Assistant asks you to sign in again.

Event titles are `Sport: Title`. Workouts without a start time are all-day events.
Start times are read as Home Assistant's local time zone.
