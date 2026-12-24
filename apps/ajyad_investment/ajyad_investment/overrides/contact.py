"""The Contact page's Clients tab (crm.api.contact.get_linked_deals) also lists the clients the
person is a related party of, and shows a client's name where CRM shows the organization."""

import frappe
from crm.api.contact import get_linked_deals as crm_get_linked_deals


@frappe.whitelist()
def get_linked_deals(contact: str):
	deals = crm_get_linked_deals(contact)
	seen = {d.name for d in deals}
	party_clients = [
		c
		for c in frappe.get_all(
			"Related Party", filters={"parenttype": "CRM Deal", "contact": contact}, pluck="parent", distinct=True
		)
		if c not in seen
	]
	if party_clients:
		deals += frappe.get_list(
			"CRM Deal",
			filters={"name": ["in", party_clients]},
			fields=[
				"name",
				"organization",
				"organization.organization_logo as organization_logo",
				"currency",
				"deal_value",
				"status",
				"email",
				"mobile_no",
				"deal_owner",
				"deal_owner.full_name as deal_owner_name",
				"modified",
			],
			order_by="modified desc",
		)

	names = [d.name for d in deals]
	details = {
		d.name: d
		for d in frappe.get_all(
			"CRM Deal",
			filters={"name": ["in", names or [""]]},
			fields=["name", "cif", "client_name", "client_type"],
		)
	}
	for deal in deals:
		extra = details.get(deal.name)
		if extra and extra.client_type:
			deal.update({"cif": extra.cif, "client_name": extra.client_name, "client_type": extra.client_type})
			deal.organization = extra.client_name or deal.organization
	return deals
