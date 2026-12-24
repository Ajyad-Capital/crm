"""The Bank Account section has two columns (owner's request): remove the third column's break."""

import frappe


def execute():
	frappe.delete_doc("Custom Field", "CRM Deal-ajyad_bank_verification_column", force=True, ignore_missing=True)
