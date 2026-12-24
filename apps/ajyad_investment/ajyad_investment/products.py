"""Subscriptions with their calculated amounts, for the /crm Product page (Clients Subscribed tab)
and the /crm Client page (Subscriptions tab)."""

import frappe
from frappe.utils import flt

from ajyad_investment.distributions import TRANSACTION

# Funds received, balance to pay and distributions to date are calculated, not stored (spec 3.8),
# so the list query cannot read them; they are added below from submitted transactions.
SUBSCRIPTION_FIELDS = [
	"name",
	"client",
	"client_name",
	"currency",
	"commitment_amount",
	"subscription_date",
	"status",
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
	return with_amounts(rows)


@frappe.whitelist()
def get_client_subscriptions(client: str) -> list[dict]:
	"""The client's subscriptions with their calculated amounts, newest first."""
	frappe.get_doc("CRM Deal", client).check_permission("read")
	rows = frappe.get_list(
		"Client Subscription",
		filters={"client": client},
		fields=[*SUBSCRIPTION_FIELDS, "product"],
		order_by="subscription_date desc, creation desc",
		limit_page_length=0,
	)
	return with_amounts(rows)


def with_amounts(rows):
	"""Add funds received, distributions to date and balance to pay, from submitted transactions."""
	totals = {}
	for t in frappe.get_all(
		TRANSACTION,
		filters={
			"subscription": ["in", [r.name for r in rows] or [""]],
			"transaction_type": ["in", ["Funds Added", "Distribution"]],
			"docstatus": 1,
		},
		fields=["subscription", "transaction_type", {"SUM": "amount", "as": "total"}],
		group_by="subscription, transaction_type",
	):
		totals[(t.subscription, t.transaction_type)] = flt(t.total)
	for row in rows:
		row["funds_received"] = totals.get((row.name, "Funds Added"), 0)
		row["distributions_to_date"] = totals.get((row.name, "Distribution"), 0)
		row["balance_to_pay"] = flt(row.commitment_amount) - row["funds_received"]
	return rows


# ---- NAV history, from the Product page's NAV History tab ------------------------------------
# Each change is saved through the product, so its NAV rules run every time.


@frappe.whitelist()
def get_nav_history(product: str) -> list[dict]:
	"""The product's NAVs, newest first, each with its change from the month before."""
	doc = frappe.get_doc("Investment Product", product)
	doc.check_permission("read")
	rows = sorted(doc.get("nav_history") or [], key=lambda r: r.nav_date)
	result, previous = [], None
	for row in rows:
		change = (flt(row.nav) - previous) / previous * 100 if previous else None
		result.append({"name": row.name, "nav_date": row.nav_date, "nav": flt(row.nav), "change_percent": change})
		previous = flt(row.nav)
	return list(reversed(result))


@frappe.whitelist()
def add_nav(product: str, nav_date: str, nav: float):
	doc = frappe.get_doc("Investment Product", product)
	doc.check_permission("write")
	doc.append("nav_history", {"nav_date": nav_date, "nav": nav})
	doc.save()


@frappe.whitelist()
def remove_nav(product: str, row: str):
	doc = frappe.get_doc("Investment Product", product)
	doc.check_permission("write")
	match = [r for r in doc.get("nav_history") or [] if r.name == row]
	if not match:
		frappe.throw(frappe._("This NAV is not on this product."))
	doc.remove(match[0])
	doc.save()
