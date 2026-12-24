# Copyright (c) 2026, Ajyad Capital
"""Client Portfolio (spec 7): each subscription with its commitment, funds received, balance and
distributions to date. Rows come from frappe.get_list, so each user sees only what they may read."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return columns(), data(filters)


def columns():
	def col(label, fieldname, fieldtype="Data", options=None, width=120):
		return {"label": _(label), "fieldname": fieldname, "fieldtype": fieldtype, "options": options, "width": width}

	return [
		col("Client", "client", "Link", "CRM Deal", 140),
		col("CIF", "cif", width=80),
		col("Client Name", "client_name", width=180),
		col("Subscription", "subscription", "Link", "Client Subscription"),
		col("Product", "product", "Link", "Investment Product", 160),
		col("Status", "status", width=100),
		col("Currency", "currency", "Link", "Currency", 70),
		col("Commitment", "commitment_amount", "Currency", "currency"),
		col("Funds Received", "funds_received", "Currency", "currency"),
		col("Balance to Pay", "balance_to_pay", "Currency", "currency"),
		col("Distributions to Date", "distributions_to_date", "Currency", "currency", 150),
	]


def data(filters):
	conditions = {k: filters[k] for k in ("client", "product", "status", "currency") if filters.get(k)}
	subscriptions = frappe.get_list(
		"Client Subscription",
		filters=conditions,
		fields=["name", "client", "client_name", "product", "status", "currency", "commitment_amount"],
		order_by="client_name asc, product asc",
	)
	if not subscriptions:
		return []

	totals = defaultdict(float)
	for row in frappe.get_list(
		"Investment Transaction",
		filters={"subscription": ["in", [s.name for s in subscriptions]], "docstatus": 1},
		fields=["subscription", "transaction_type", {"SUM": "amount", "as": "total"}],
		group_by="subscription, transaction_type",
	):
		totals[(row.subscription, row.transaction_type)] = flt(row.total)

	cifs = dict(
		frappe.get_all(
			"CRM Deal",
			filters={"name": ["in", list({s.client for s in subscriptions})]},
			fields=["name", "cif"],
			as_list=True,
		)
	)
	rows = []
	for s in subscriptions:
		received = totals[(s.name, "Funds Added")]
		rows.append(
			{
				"client": s.client,
				"cif": cifs.get(s.client),
				"client_name": s.client_name,
				"subscription": s.name,
				"product": s.product,
				"status": s.status,
				"currency": s.currency,
				"commitment_amount": s.commitment_amount,
				"funds_received": received,
				"balance_to_pay": flt(s.commitment_amount) - received,
				"distributions_to_date": totals[(s.name, "Distribution")],
			}
		)
	return rows
