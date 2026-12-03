"""Written content for the learning section (packet TASK-002, T-002).

komy writes blog articles (placement blog) and written lessons (placement
academy) in English and Swahili. This task stores unapproved drafts only:
approval, withdrawal and visibility come with packet TASK-003's own
additive migration. The records hold komy's typed content, not farmer
data, so they use a plain manager (no GuardedManager) and are reached
through the content services, which apply the policy module's komy check.
"""
import uuid

from django.db import models

from apps.core import clock


class WrittenItem(models.Model):
    """One written item: a blog article or an academy lesson, in two
    languages, saved as an unapproved draft (packet TASK-002)."""

    KIND_WRITTEN = "written"
    PLACEMENT_BLOG = "blog"
    PLACEMENT_ACADEMY = "academy"
    PLACEMENTS = [
        (PLACEMENT_BLOG, "Blog article"),
        (PLACEMENT_ACADEMY, "Academy lesson"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, default=KIND_WRITTEN)
    placement = models.CharField(max_length=10, choices=PLACEMENTS)
    title_en = models.CharField(max_length=200)
    title_sw = models.CharField(max_length=200)
    text_en = models.TextField(blank=True, default="")
    text_sw = models.TextField(blank=True, default="")
    fingerprint = models.CharField(max_length=64)
    author_account_id = models.CharField(max_length=40)
    created_at = models.DateTimeField(default=clock.now)
    updated_at = models.DateTimeField(default=clock.now)

    def title(self, language):
        return self.title_sw if language == "sw" else self.title_en

    def text(self, language):
        return self.text_sw if language == "sw" else self.text_en

    def __str__(self):
        return self.title_en
