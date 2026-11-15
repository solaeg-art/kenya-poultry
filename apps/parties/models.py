"""Accounts, parties, role assignments, groups and terms (TASK-001).

A party can hold several role assignments, each with its own scope, and a
session carries exactly one of them (Q-052 d, ADR-004).
"""
import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models

from apps.core import clock

ROLE_HELPER = "helper"
ROLE_SUPPLIER = "supplier"
ROLE_PICKUP = "pickup"
ROLE_KOMY = "komy"
PARTY_ROLES = [(ROLE_HELPER, "Helper"), (ROLE_SUPPLIER, "Supplier"), (ROLE_PICKUP, "Pickup agrovet")]


class AccountManager(BaseUserManager):
    def create_account(self, phone, **fields):
        account = self.model(phone=phone, **fields)
        account.set_unusable_password()
        account.save()
        return account


class Account(AbstractBaseUser):
    """A person who signs in: komy, or a party's contact person.

    Sign-in is by a one-time code to the phone (TB1); komy also needs an
    authenticator second factor (TB2). No password is ever set.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=20, unique=True)
    is_komy = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    party = models.OneToOneField("Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="account")
    sessions_revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=clock.now)

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []
    objects = AccountManager()

    @property
    def is_staff(self):
        return self.is_komy and self.is_active

    @property
    def is_superuser(self):
        return False

    def has_perm(self, perm, obj=None):
        return self.is_komy and self.is_active

    def has_module_perms(self, app_label):
        return self.is_komy and self.is_active


class Party(models.Model):
    KIND_HELPER = "helper"
    KIND_SUPPLIER = "supplier"
    KIND_AGROVET = "agrovet"
    KINDS = [(KIND_HELPER, "Helper"), (KIND_SUPPLIER, "Supplier"), (KIND_AGROVET, "Agrovet")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=20, choices=KINDS)
    organisation = models.CharField(max_length=120)
    contact_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    is_lead_farmer = models.BooleanField(default=False)
    business_registration_ref = models.CharField(max_length=60, blank=True, default="")
    business_registration_checked_on = models.DateField(null=True, blank=True)
    licensed_agrovet_ref = models.CharField(max_length=60, blank=True, default="")
    licensed_agrovet_checked_on = models.DateField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=clock.now)
    # Q-067: kept while the party takes part and 3 years after its last record.
    last_record_at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()
    # Set when a deletion before 3 years leaves only a tombstone (Q-067).
    tombstoned_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_licensed_agrovet(self):
        return bool(self.licensed_agrovet_ref and self.licensed_agrovet_checked_on)

    @property
    def is_checked(self):
        return bool(self.business_registration_ref and self.business_registration_checked_on)

    def __str__(self):
        return f"{self.organisation} ({self.kind})"


class RoleAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    party = models.ForeignKey(Party, on_delete=models.CASCADE, related_name="roles")
    role = models.CharField(max_length=20, choices=PARTY_ROLES)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["party", "role"], name="one_assignment_per_role")]


class Group(models.Model):
    """Farmers around one pickup agrovet (FR-021)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80, unique=True)
    area = models.CharField(max_length=80)
    pickup_agrovet = models.ForeignKey(Party, on_delete=models.PROTECT, related_name="pickup_groups")
    created_at = models.DateTimeField(default=clock.now)

    def __str__(self):
        return self.name


class TermsVersion(models.Model):
    """Written terms for one role, with the duties list (Q-057).
    Configuration only, no personal data; allow-listed in the admin."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=20, choices=PARTY_ROLES)
    version = models.CharField(max_length=20)
    text = models.TextField()
    duties = models.JSONField(default=list)
    current = models.BooleanField(default=False)
    published_at = models.DateTimeField(default=clock.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "version"], name="terms_role_version"),
            models.UniqueConstraint(fields=["role"], condition=models.Q(current=True), name="one_current_terms_per_role"),
        ]

    def __str__(self):
        return f"{self.role} terms {self.version}"


class TermsAcceptance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    party = models.ForeignKey(Party, on_delete=models.CASCADE, related_name="acceptances")
    terms_version = models.ForeignKey(TermsVersion, on_delete=models.PROTECT)
    duties = models.JSONField()
    accepted_at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["party", "terms_version"], name="one_acceptance_per_version")]
