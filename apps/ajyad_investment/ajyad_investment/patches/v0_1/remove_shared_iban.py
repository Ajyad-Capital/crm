"""The owner removed the Shared IBAN Allowed field: an IBAN can now belong to one client only."""

import frappe


def execute():
	for field in ("allow_shared_iban", "shared_iban_allowed_by"):
		frappe.delete_doc("Custom Field", f"CRM Deal-{field}", force=True, ignore_missing=True)
