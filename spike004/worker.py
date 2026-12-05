"""Spike-only gunicorn worker (T-013, packet route (c)).

The normal threaded worker with one difference: the WSGI application it loads
is wrapped by spike004.waiting, which puts the waiting address in front of
the platform. Selected only by the spike start configuration
(spike004/gunicorn_spike.py); without the switch gunicorn uses its own worker
and this module never loads.
"""
from gunicorn.workers.gthread import ThreadWorker

from spike004 import waiting


class Spike004ThreadWorker(ThreadWorker):
    def load_wsgi(self):
        super().load_wsgi()
        self.wsgi = waiting.wrap(self.wsgi)
