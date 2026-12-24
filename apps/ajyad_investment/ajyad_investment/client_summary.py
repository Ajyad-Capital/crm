"""Lists for the Related Records panel on the /crm Client page.

Read through frappe.get_list, so each list holds only what the user may read. Masked
numbers (document number, IBAN, tax ID) are not returned at all.
"""

import frappe
from frappe import _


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
		"related_parties": _list(
			"Related Party",
			filters={"client": client},
			fields=["name", "contact", "contact_name", "ownership_percent", "signing_authority"],
			order_by="idx asc, creation asc",
			with_roles=True,
		),
		"documents": _list(
			"Client Document",
			or_filters=document_filters,
			fields=["name", "document_type", "status", "expiry_date", "contact", "organization", "client"],
			order_by="expiry_date asc",
		),
		"subscriptions": _list(
			"Client Subscription",
			filters={"client": client},
			fields=["name", "product", "currency", "commitment_amount", "status", "subscription_date"],
			order_by="subscription_date desc",
		),
	}


def _list(doctype, with_roles=False, **kw):
	if not frappe.has_permission(doctype, "read"):
		return None
	rows = frappe.get_list(doctype, **kw)
	if with_roles and rows:
		roles = frappe.get_all(
			"Related Party Role",
			filters={"parenttype": doctype, "parent": ["in", [r.name for r in rows]]},
			fields=["parent", "role"],
			order_by="idx asc",
		)
		for row in rows:
			row.roles = [_(r.role) for r in roles if r.parent == row.name]
	return rows
