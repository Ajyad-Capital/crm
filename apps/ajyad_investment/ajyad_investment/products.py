"""The /crm Product page: the clients subscribed to a product."""

import frappe

SUBSCRIPTION_FIELDS = [
	"name",
	"client",
	"client_name",
	"currency",
	"commitment_amount",
	"subscription_date",
	"status",
	"funds_received",
	"balance_to_pay",
	"distributions_to_date",
]


@frappe.whitelist()
def get_subscribed_clients(product: str) -> list[dict]:
	"""The product's subscriptions with each client's CIF, newest first. Only what the user may
	read is listed: subscriptions they can read, and the CIF of clients they can read."""
	frappe.get_doc("Investment Product", product).check_permission("read")
	rows = frappe.get_list(
		"Client Subscription",
		filters={"product": product},
		fields=SUBSCRIPTION_FIELDS,
		order_by="subscription_date desc, creation desc",
		limit_page_length=0,
	)
	cifs = {
		d.name: d.cif
		for d in frappe.get_list(
			"CRM Deal",
			filters={"name": ["in", list({r.client for r in rows}) or [""]]},
			fields=["name", "cif"],
			limit_page_length=0,
		)
	}
	for row in rows:
		row["cif"] = cifs.get(row.client)
	return rows
