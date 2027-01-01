"""Sends planner models to their own database (ADR-002, ADR-015).

The plan row lives in the planner database only; the arrangement record
and the invalid-input count live in the platform database (default) only.
Every model of every other app stays exactly where the existing audit
router put it: migrations run on default, never on the planner database,
and the planner's migrations never run on the platform database. The
router is registered ahead of the audit router (config.settings.base).
"""


class PlannerRouter:
    # The planner models that live in the platform database (ADR-002).
    PLATFORM_MODELS = frozenset({
        "arrangement", "invalidinputcount", "outcomecount", "plantimebucket",
        "limitscheckstatus", "limitscount", "tableerrorcount", "step2count",
        # TASK-036: the Claude money ledger (ADR-007), platform database only.
        "claudemonth", "clauderate", "claudesettings", "claudeentry", "claudecost",
        # TASK-037: the release facts (kept, released by which path, how late).
        "claudeevent",
        # TASK-038: each hourly run's money tidy-up counts and failed reach.
        "claudetidyrun",
        # TASK-038 pass 2: a failed step 2 settle's link from its hold to the set-aside it drew from.
        "claudedrawlink",
        # TASK-039: the pause days (by cause) and late confirmations by outcome.
        "claudeday",
        # TASK-048: the picture company's launch and first real sending times and its two alert marks.
        "picturecompany",
        # TASK-049: the picture pot (month, set-asides, budget passes, days, settings).
        "picturemonth", "pictureentry", "picturepass", "pictureday", "picturesettings",
        # TASK-051: picture holds, call leases, the loop's heartbeat and the counts.
        "picturehold", "picturelease", "pictureloop", "picturecount",
        # TASK-056: the day's overall count of new starts and the submits it turned away.
        "dailylimitcount",
        # TASK-057: submits turned away by the per-address limit (a day and a number).
        "addressturnawaycount",
        # TASK-062: komy's report counts, the harm pause and the submits it turned away.
        "reportcount", "harmpause", "harmturnawaycount",
        # TASK-063: held results and set-asides kept during a pause.
        "resultmark",
        # TASK-064: komy's findings.
        "harmfinding",
        # TASK-065: the resume's progress and loaded versions.
        "resumerun",
        # TASK-066: the remake attempts of a day.
        "remakecount"})

    def _db(self, model):
        if model._meta.app_label != "planner":
            return None
        if model._meta.model_name in self.PLATFORM_MODELS:
            return "default"
        return "planner"

    def db_for_read(self, model, **hints):
        return self._db(model)

    def db_for_write(self, model, **hints):
        return self._db(model)

    def allow_relation(self, obj1, obj2, **hints):
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label != "planner":
            # Another app: the audit router decides, as at Base-sha.
            return None
        # makemigrations passes the object name ("Arrangement"), the
        # migration operations pass the model name ("arrangement"): compare
        # without case.
        if (model_name or "").lower() in self.PLATFORM_MODELS:
            wanted = "default"
        else:
            wanted = "planner"
        return db == wanted
