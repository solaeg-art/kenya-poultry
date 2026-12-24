"""Log controls of the planner (TASK-008, F-015; AC5 and AC7).

No private link and no answer a farmer typed may reach a log line or an
error email. Three controls, all installed by the planner app's own start
(apps/planner/apps.py) because config/settings/base.py is not changed:

1. A redaction filter. Any token-shaped value (64 hexadecimal characters),
   any picture key (32 hexadecimal characters), any path segment after
   /planner/<lang>/p/ and anything after /planner/pic/ is replaced in the
   message of a log record. A filter on a logger does not see the records
   its child loggers pass up (django.security.* are children), so the
   filter is attached to the handlers that the records reach, as well as
   to the request and security loggers.
2. For a request under /planner/, an unhandled error is logged without
   the request (its address and its POST values) and without the error's
   own text, which may repeat an input: only the error's class name and
   the file, line and function of each step remain. Django's mail-admins
   handler then has nothing of the farmer to put in an email, whatever
   ADMINS is set to.
3. The AI client library's loggers are set to warning.

The filter runs in every switch state and reads nothing but the record.
"""
import logging
import re

TOKEN = re.compile(r"[0-9a-fA-F]{64}")
LINK_SEGMENT = re.compile(r"(/planner/[^/\s]*/p/)[^/\s?#'\"]*")
PICTURE_KEY = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")
PICTURE_PATH = re.compile(r"(/planner/pic/)[^\s'\"]+")
ADDRESS = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b")
REDACTED = "[REDACTED]"
PLANNER_PREFIX = "/planner/"
AI_LOGGERS = ("anthropic", "httpx", "httpcore")
FILTERED_LOGGERS = ("django", "django.request", "django.security", "django.server", "gunicorn.error")


def redact(text):
    """The text with every token-shaped value, picture key, link segment and
    picture address replaced."""
    for segment in (LINK_SEGMENT, PICTURE_PATH):
        text = segment.sub(lambda match: match.group(1) + REDACTED, text)
    return PICTURE_KEY.sub(REDACTED, TOKEN.sub(REDACTED, text))


def _planner_request(record):
    request = getattr(record, "request", None)
    path = getattr(request, "path", None)
    return isinstance(path, str) and path.startswith(PLANNER_PREFIX)


def _steps(exc_info):
    """Class name and file, line and function of each step; no source
    text, no error text, no values."""
    kind, _value, trace = exc_info
    lines = [f"error class {getattr(kind, '__name__', 'unknown')}"]
    while trace is not None:
        code = trace.tb_frame.f_code
        lines.append(f"  {code.co_filename}:{trace.tb_lineno} in {code.co_name}")
        trace = trace.tb_next
    return "\n".join(lines)


class RedactionFilter(logging.Filter):
    """Never drops a record; rewrites it so it holds no token, no link
    segment and, for a planner request's unhandled error, no request and
    no error text."""

    def filter(self, record):
        try:
            if _planner_request(record):
                text = "Error on a planner address; details withheld"
                if record.exc_info and record.exc_info[0] is not None:
                    text += "\n" + _steps(record.exc_info)
                record.msg, record.args = text, ()
                record.message = text  # the cached copy some handlers fall back on
                record.request = None
                record.exc_info = record.exc_text = None
                return True
            message = record.getMessage()
            cleaned = redact(message)
            if record.name.startswith("django"):
                # Django's own records (a refused host header, a request
                # line of the development server) may carry the visitor's
                # internet address.
                cleaned = ADDRESS.sub(REDACTED, cleaned)
                if record.name == "django.server" and PLANNER_PREFIX in message:
                    cleaned = "Request to a planner address; details withheld"
            if cleaned != message:
                record.msg, record.args = cleaned, ()
            if hasattr(record, "message"):
                record.message = cleaned
            if record.exc_info and not record.exc_text:
                # Formatted here, so the cached text a handler appends to
                # the line is the redacted one.
                record.exc_text = logging.Formatter().formatException(record.exc_info)
            if record.exc_text:
                record.exc_text = redact(record.exc_text)
        except Exception:  # noqa: BLE001 - a log filter never breaks a request
            record.msg, record.args = "Log record withheld", ()
            record.exc_info = record.exc_text = None
        return True


FILTER = RedactionFilter()


def _attach(target):
    if FILTER not in target.filters:
        target.addFilter(FILTER)


def install():
    """Attach the filter to the handlers django's records reach (the root
    logger's and the django loggers') and to the request and security
    loggers, and set the AI library's loggers to warning. Safe to call
    again."""
    root = logging.getLogger()
    for name in FILTERED_LOGGERS:
        logger = logging.getLogger(name)
        _attach(logger)
        for handler in logger.handlers:
            _attach(handler)
    for handler in root.handlers:
        _attach(handler)
    for name in AI_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
