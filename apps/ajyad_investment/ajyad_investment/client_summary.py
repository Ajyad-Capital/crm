"""Lists for the Related Records panel on the /crm Client page.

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
		"related_parties": [
			{"contact": r.contact, "contact_name": r.contact_name, "signing_authority": r.signing_authority}
			for r in deal.get("related_parties") or []
		],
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


def _list(doctype, **kw):
	if not frappe.has_permission(doctype, "read"):
		return None
	return frappe.get_list(doctype, **kw)
