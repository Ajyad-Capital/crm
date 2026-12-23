"""Client bank account rules (spec 4.6). Messages name the row, never the IBAN."""

import frappe
from frappe import _

from ajyad_investment.client_rules import throw_problems
from ajyad_investment.iban import is_valid_iban, normalize_iban

COMPLIANCE = "Compliance"


def validate_bank_accounts(doc, method=None):
	rows = doc.get("bank_accounts") or []
	if not rows:
		return

	in_import = bool(frappe.flags.in_ajyad_import)
	before = doc.get_doc_before_save()
	previous = {row.name: row for row in (before.get("bank_accounts") if before else None) or []}
	problems, warnings = [], []
	seen = set()

	for row in rows:
		label = _("Bank account row {0}").format(row.idx)
		row.iban = normalize_iban(row.iban)
		valid = is_valid_iban(row.iban)

		if not valid:
			problems.append(_("{0}: the IBAN is not valid.").format(label))
		elif row.iban in seen:
			problems.append(_("{0}: this IBAN is already listed on this client.").format(label))
		seen.add(row.iban)

		if row.is_verified and not (row.verification_method and row.verification_date):
			message = _("{0}: a verified account needs a verification method and date.").format(label)
			(warnings if in_import else problems).append(message)

		check_shared_iban(doc, row, previous.get(row.name), valid, label, problems)

		if valid and row.bank:
			country = frappe.db.get_value("Client Bank", row.bank, "country")
			code = (frappe.db.get_value("Country", country, "code") or "").upper()
			if code and code != row.iban[:2]:
				warnings.append(_("{0}: the IBAN country differs from the bank's country.").format(label))

	if sum(1 for row in rows if row.is_primary) > 1:
		problems.append(_("Only one bank account can be primary."))

	throw_problems(problems)
	for message in warnings:
		frappe.msgprint(message, indicator="orange", alert=True)


def check_shared_iban(doc, row, previous_row, valid, label, problems):
	newly_allowed = row.allow_shared_iban and not (previous_row and previous_row.allow_shared_iban)
	if newly_allowed:
		if COMPLIANCE in frappe.get_roles():
			row.shared_iban_allowed_by = frappe.session.user
		else:
			problems.append(_("{0}: only Compliance can allow an IBAN that another client uses.").format(label))
	if not row.allow_shared_iban:
		row.shared_iban_allowed_by = None

	if valid and not row.allow_shared_iban and frappe.db.exists(
		"Client Bank Account",
		{"iban": row.iban, "parenttype": "CRM Deal", "parentfield": "bank_accounts", "parent": ["!=", doc.name]},
	):
		problems.append(
			_("{0}: another client already has this IBAN. Compliance can allow it.").format(label)
		)
