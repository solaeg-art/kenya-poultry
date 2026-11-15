"""Catalogue limits (FR-022, CON-004, ADR-008).

Antibiotics and other prescription-only medicines cannot exist as products:
there is no class for them, and names that identify one are refused as a
second line of defence. Non-prescription veterinary items can be listed
only by a supplier recorded as a licensed agrovet.
"""
import re

from django.core.exceptions import ValidationError

from apps.core import switches

PRESCRIPTION_ONLY_TERMS = [
    "antibiotic", "amoxicillin", "ampicillin", "colistin", "doxycycline", "enrofloxacin", "erythromycin",
    "florfenicol", "gentamicin", "neomycin", "norfloxacin", "oxytetracycline", "penicillin", "sulfa",
    "sulphadimidine", "sulfonamide", "tetracycline", "tilmicosin", "trimethoprim", "tylosin", "ciprofloxacin",
    "prescription",
]


def validate_product(product):
    from apps.orders.models import PRODUCT_CLASSES

    if product.product_class not in dict(PRODUCT_CLASSES):
        raise ValidationError("Unknown product class; prescription-only products cannot be catalogued.")
    text = f"{product.name} {product.input_type}".lower()
    for term in PRESCRIPTION_ONLY_TERMS:
        if re.search(rf"\b{re.escape(term)}", text):
            raise ValidationError("Antibiotics and other prescription-only medicines cannot be catalogued (FR-022).")


def class_open(product_class):
    return switches.pillar_on("group_buying") and switches.class_on(product_class)


def supplier_may_list(party, product):
    from apps.orders.models import CLASS_NON_PRESCRIPTION

    if product.product_class == CLASS_NON_PRESCRIPTION:
        return party.is_licensed_agrovet
    return True
