"""The client's bank account (spec 4.6), kept on the client itself: one per client. Messages
never show the IBAN.

The account is optional, but once any of its details is entered, all the required ones are
needed: bank name, country, account holder name, IBAN, SWIFT / BIC code and account currency.
"""

import re

import frappe
from frappe import _

from ajyad_investment.client_rules import throw_problems
from ajyad_investment.iban import is_valid_iban, normalize_iban

COMPLIANCE = "Compliance"

# What marks an account as entered (country and currency may arrive filled from site defaults).
ENTERED = ("bank_name", "iban", "swift_code", "account_holder_name")
REQUIRED = {
	"bank_name": "Bank Name",
	"bank_country": "Country",
	"account_holder_name": "Account Holder Name",
	"iban": "IBAN",
	"swift_code": "SWIFT / BIC Code",
	"account_currency": "Account Currency",
}

# 4-letter bank code, 2-letter country code, 2-character location, optional 3-character branch
SWIFT_PATTERN = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def normalize_swift(value: str | None) -> str:
	return re.sub(r"\s+", "", value or "").upper()


def is_valid_swift(value: str | None) -> bool:
	return bool(SWIFT_PATTERN.match(normalize_swift(value)))


def validate_bank_account(doc, method=None):
	"""CRM Deal validate."""
	if not doc.get("client_type"):
		return
	for field in ("bank_name", "account_holder_name"):
		doc.set(field, (doc.get(field) or "").strip())
	doc.iban = normalize_iban(doc.get("iban")) or None
	doc.swift_code = normalize_swift(doc.get("swift_code")) or None

	check_shared_iban_permission(doc)
	if not any(doc.get(field) for field in ENTERED):
		return

	problems, label = [], _("Bank account")
	missing = [_(name) for field, name in REQUIRED.items() if not doc.get(field)]
	if missing:
		problems.append(_("{0}: enter {1}.").format(label, ", ".join(missing)))
	if doc.iban and not is_valid_iban(doc.iban):
		problems.append(_("{0}: the IBAN is not valid.").format(label))
	if doc.swift_code and not is_valid_swift(doc.swift_code):
		problems.append(
			_("{0}: the SWIFT / BIC code must be 8 or 11 characters: bank, country, location and optional branch.").format(label)
		)
	if doc.iban and not doc.allow_shared_iban and frappe.db.exists(
		"CRM Deal", {"iban": doc.iban, "name": ["!=", doc.name or ""]}
	):
		problems.append(_("{0}: another client already has this IBAN. Compliance can allow it.").format(label))
	throw_problems(problems)

	if doc.bank_country and doc.iban:
		code = (frappe.db.get_value("Country", doc.bank_country, "code") or "").upper()
		if code and code != doc.iban[:2]:
			frappe.msgprint(
				_("{0}: the IBAN country differs from the bank's country.").format(label),
				indicator="orange",
				alert=True,
			)


def check_shared_iban_permission(doc):
	before = doc.get_doc_before_save()
	newly_allowed = doc.allow_shared_iban and not (before and before.get("allow_shared_iban"))
	if newly_allowed:
		if COMPLIANCE not in frappe.get_roles():
			throw_problems([_("Bank account: only Compliance can allow an IBAN that another client uses.")])
		doc.shared_iban_allowed_by = frappe.session.user
	if not doc.allow_shared_iban:
		doc.shared_iban_allowed_by = None
