"""CIF issuing (spec 4.4).

The CRM issues the next number from Ajyad CRM Settings.next_cif. The settings row is locked
while it is read and moved on, so two conversions at once never get the same number. A CIF is
unique and never changes; only conversion and the import may set one.
"""

import frappe
from frappe import _
from frappe.utils import cint

SETTINGS = "Ajyad CRM Settings"


def issue_cif() -> str:
	number = cint(frappe.db.get_single_value(SETTINGS, "next_cif", for_update=True))
	if number <= 0:
		frappe.throw(_("Set the next CIF in Ajyad CRM Settings before converting prospects."))

	_pause()
	while frappe.db.exists("CRM Deal", {"cif": str(number)}):
		number += 1  # skip numbers an import already used

	# Update the locked row in place. set_single_value deletes and re-inserts the row, which
	# deadlocks against a second conversion already waiting for the lock.
	singles = frappe.qb.DocType("Singles")
	(
		frappe.qb.update(singles)
		.set(singles.value, number + 1)
		.where((singles.doctype == SETTINGS) & (singles.field == "next_cif"))
	).run()
	frappe.db.value_cache.pop(SETTINGS, None)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return str(number)


def _pause():
	"""No-op. Tests patch it to hold the lock and prove a second conversion waits."""


def may_set_cif() -> bool:
	return bool(frappe.flags.ajyad_issuing_cif or frappe.flags.in_ajyad_import)


def validate_cif(doc, method=None):
	doc.cif = (doc.cif or "").strip() or None
	before = doc.get_doc_before_save()
	old = before.cif if before else None
	if doc.cif == old:
		return
	if old:
		frappe.throw(_("A client's CIF cannot be changed."))
	if not may_set_cif():
		frappe.throw(_("A CIF is issued by Convert to Client or by the import, not typed in."))
	if frappe.db.exists("CRM Deal", {"cif": doc.cif, "name": ["!=", doc.name]}):
		frappe.throw(_("Another client already has this CIF."), frappe.UniqueValidationError)
