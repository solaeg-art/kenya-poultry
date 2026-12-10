"""Publish notice v2.0 with "the platform" in the request route (T-032).

Farmers who accepted v1.0 keep pointing at the unchanged v1.0 row; neither
that row nor any earlier migration is edited. v2.0 copies the current
version's other fields (lawful basis, recipients including the controller
entry, tips sentence) and becomes the current version.
"""
from django.db import migrations

NEW_VERSION = "v2.0"
NEW_ROUTE = "Call or SMS the platform's support number to see, correct or delete your data."


def publish(apps, schema_editor):
    NoticeVersion = apps.get_model("farmers", "NoticeVersion")
    if NoticeVersion.objects.filter(version=NEW_VERSION).exists():
        return
    current = NoticeVersion.objects.filter(current=True).first()
    if current is None:
        return
    NoticeVersion.objects.filter(current=True).update(current=False)
    NoticeVersion.objects.create(
        version=NEW_VERSION,
        lawful_basis=current.lawful_basis,
        recipients=list(current.recipients),
        request_route=NEW_ROUTE,
        mentions_tips=current.mentions_tips,
        current=True,
    )


def unpublish(apps, schema_editor):
    NoticeVersion = apps.get_model("farmers", "NoticeVersion")
    NoticeAcceptance = apps.get_model("farmers", "NoticeAcceptance")
    new = NoticeVersion.objects.filter(version=NEW_VERSION).first()
    if new is None or NoticeAcceptance.objects.filter(notice_version=new).exists():
        return
    new.delete()
    previous = NoticeVersion.objects.order_by("-published_at").first()
    if previous is not None:
        NoticeVersion.objects.filter(pk=previous.pk).update(current=True)


class Migration(migrations.Migration):
    dependencies = [
        ("farmers", "0005_opt_out_clearing"),
        ("core", "0002_protections_and_release1"),
    ]

    operations = [migrations.RunPython(publish, unpublish)]
