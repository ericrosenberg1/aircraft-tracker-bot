# Sentry — Aircraft Tracker Bot

Project: `rosenberg-digital/aircraft-tracker-bot` · platform `python`

## Activation

Set `AIRCRAFT_TRACKER_SENTRY_DSN` in the bot's environment:

```sh
export AIRCRAFT_TRACKER_SENTRY_DSN="https://1746c089b62a395b6a6d13c15316cebf@o4507525754060800.ingest.us.sentry.io/4511429854756864"
```

Errors are reported automatically. Sentry is a no-op if the var is unset.

sentry-sdk is pinned `>=3.0.2,<4`. The options live in `sentry_setup.py`: `data_collection` holds off the user, cookies, headers, query strings, and request bodies that 3.x collects by default, and `LoggingIntegration(level=None, breadcrumb_level=INFO, event_level=ERROR)` keeps `logger.error` and `logger.exception` making events. `tests/test_sentry_data_collection.py` reads the captured envelopes.
