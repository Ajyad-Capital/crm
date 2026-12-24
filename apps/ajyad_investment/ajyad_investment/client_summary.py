"""The documents list for the Related Records panel on the /crm Client page. Related parties and
subscriptions have their own page tabs.

Read through frappe.get_list, so each list holds only what the user may read. Masked
numbers (document number, IBAN, tax ID) are not returned at all.
"""

import frappe


@frappe.whitelist()
def client_summary(client: str) -> dict:
	deal = frappe.get_doc("CRM Deal", client)
	deal.check_permission("read")

	contacts = [row.contact for row in deal.contacts if row.contact]
	document_filters = [["client", "=", client]]
	if contacts:
		document_filters = [["client", "=", client], ["contact", "in", contacts]]
	if deal.organization:
		document_filters.append(["organization", "=", deal.organization])

	return {
		"documents": _list(
			"Client Document",
			or_filters=document_filters,
			fields=["name", "document_type", "status", "expiry_date", "contact", "organization", "client"],
			order_by="expiry_date asc",
		),
	}


def _list(doctype, **kw):
	if not frappe.has_permission(doctype, "read"):
		return None
	return frappe.get_list(doctype, **kw)
