"""Group membership: each farmer belongs to exactly one group around one
pickup agrovet (FR-021, Q-022, TASK-001 AC1)."""
from django.db import transaction

from apps.core import audit, policy
from apps.farmers.models import Farmer


class GroupRefused(ValueError):
    pass


@transaction.atomic
def assign(actor, farmer_id, group):
    policy.require_komy(actor, "farmer.assign_group")
    with policy.system_scope("groups.assign"):
        farmer = Farmer.objects.select_for_update().get(id=farmer_id)
        if farmer.group_id and farmer.group_id != group.id:
            raise GroupRefused("This farmer already belongs to another group; a farmer is in one group only.")
        farmer.group = group
        farmer.save(update_fields=["group"])
    audit.event(actor, "farmer.group_assigned", subject=farmer.id, record=farmer, group=str(group.id))
    return farmer
