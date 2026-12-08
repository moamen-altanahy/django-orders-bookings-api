"""Fills the request fields the console format prints, so a log line never breaks on a missing key."""

import logging


class RequestDefaults(logging.Filter):
    def filter(self, record):
        for field, default in (
            ("request_id", "-"),
            ("path", "-"),
            ("status", "-"),
            ("duration_ms", "-"),
            ("method", "-"),
        ):
            if not hasattr(record, field):
                setattr(record, field, default)
        return True
