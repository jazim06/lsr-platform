"""Matter types (P1-23), shown to users as "Case Type": who the advocate is working for.

A bank matter is the original flow: a bank sends a borrower's file, queries go to the bank and the
output is a Legal Scrutiny Report. Individual and corporate clients (a buyer checking a property
before purchase, an owner wanting a title opinion, a company doing due diligence) have no bank,
branch or loan: queries go to the client and the output is a title verification report.

The document reading and the checks are the same for every matter type; only the parties, the
wording addressed to them and the report format change.
"""
from typing import Optional

BANK = "bank"
INDIVIDUAL = "individual"
CORPORATE = "corporate"

MATTER_TYPES = (BANK, INDIVIDUAL, CORPORATE)

# Who the advocate's client is in a non-bank matter. Free text is refused so reports stay consistent.
CLIENT_ROLES = (
    "Prospective Purchaser",
    "Owner / Vendor",
    "Developer / Builder",
    "Other",
)


def normalise_matter_type(value: Optional[str]) -> str:
    """Rows created before P1-23 have no matter type: they are bank matters."""
    v = (value or "").strip().lower()
    return v if v in MATTER_TYPES else BANK


def is_bank(matter_type: Optional[str]) -> bool:
    return normalise_matter_type(matter_type) == BANK


def matter_label(matter_type: Optional[str]) -> str:
    return {
        BANK: "Bank",
        INDIVIDUAL: "Individual client",
        CORPORATE: "Corporate client",
    }[normalise_matter_type(matter_type)]


def report_title(matter_type: Optional[str]) -> str:
    return "LEGAL SCRUTINY REPORT (TITLE OPINION)" if is_bank(matter_type) else "TITLE VERIFICATION REPORT (LEGAL OPINION)"


def report_ref_prefix(matter_type: Optional[str]) -> str:
    return "LSR" if is_bank(matter_type) else "TVR"
