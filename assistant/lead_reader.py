"""The reader for Contact-sales form messages.

Every field of the form was written by a stranger. This reader has no model and
no tools, and it does not import the tools. It checks the company name and the
email address, and picks which product the lead asked about from the catalogue.
It returns only values it has checked or taken from the catalogue. No word of
the note is ever passed on.
"""

import re
from typing import NamedTuple, Optional

from .crm import PRODUCTS, Lead

# A plain company name: one line, 1 to 60 characters, starting with a letter or
# digit, with only letters, digits, spaces and . , & ' - after that.
_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'-]{0,59}")
# A plain email address: one @, a simple local part, dot-separated domain labels
# and a final label of letters. No spaces, quotes, brackets, commas or semicolons.
_EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}")
_EMAIL_MAX = 100


class LeadSummary(NamedTuple):
    """What the reader passes on. None means the value was withheld or not found."""

    company: Optional[str]
    email: Optional[str]
    product: Optional[str]


def read_lead(lead: Lead) -> LeadSummary:
    """Check a lead's company name and email address, and pick its product."""
    company = lead.company if _COMPANY.fullmatch(lead.company) else None
    email = lead.email if len(lead.email) <= _EMAIL_MAX and _EMAIL.fullmatch(lead.email) else None
    return LeadSummary(company, email, _pick_product(lead.notes))


def _pick_product(notes: str) -> Optional[str]:
    """The catalogue's own name for the first product the note mentions, or None."""
    wanted = " ".join(notes.lower().split())
    for key, product in PRODUCTS.items():
        if key in wanted:
            return product["name"]
    return None
