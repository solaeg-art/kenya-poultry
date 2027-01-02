"""TASK-071: the test-only part inside the web processes of the server runs.
Only `tests/planner_task071_settings.py` loads it.

The made-up front-door name below cannot be looked up, with no request to any
name server. With NAKURU_TASK071_REFUSAL set, every request to the AI
stand-in ends in a made-up lasting refusal, after the stand-in's own delay.
"""
import os
import socket

from django.apps import AppConfig

UNKNOWN_DOOR = "front-door.invalid"
REFUSAL = "NAKURU_TASK071_REFUSAL"


class Task071Server(AppConfig):
    name = "tests.planner_task071_server"

    def ready(self):
        from apps.planner import standin

        look = socket.getaddrinfo

        def looked(host, *args, **kwargs):
            if host == UNKNOWN_DOOR:
                raise socket.gaierror("made-up: no such name")
            return look(host, *args, **kwargs)

        socket.getaddrinfo = looked
        if os.environ.get(REFUSAL):
            record = standin.record

            def refused(*args, **kwargs):
                standin.answer(401, "authentication_error")
                return record(*args, **kwargs)

            standin.record = refused
