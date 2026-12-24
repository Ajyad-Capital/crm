# Copyright (c) 2026, Ajyad Capital
"""Distribution Statement (spec 7): every distribution of one product and period, with how it was
calculated. Rows come from frappe.get_list, so each user sees only what they may read."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("product"):
		frappe.throw(_("Choose a product."))
	return columns(), data(filters)


def columns():
	def col(label, fieldname, fieldtype="Data", options=None, width=110):
		return {"label": _(label), "fieldname": fieldname, "fieldtype": fieldtype, "options": options, "width": width}

	return [
		col("Transaction", "name", "Link", "Investment Transaction", 150),
		col("Period", "period_label", width=90),
		col("Client", "client", "Link", "CRM Deal", 140),
		col("CIF", "cif", width=80),
		col("Client Name", "client_name", width=170),
		col("Deposit", "funding_transaction", "Link", "Investment Transaction", 150),
		col("From", "accrual_start", "Date", width=95),
		col("To", "period_end", "Date", width=95),
		col("Days", "days", "Int", width=60),
		col("Currency", "currency", "Link", "Currency", 70),
		col("Principal", "principal_amount", "Currency", "currency"),
		col("Rate %", "annual_return_percent", "Percent", width=70),
		col("Basis", "day_count_basis", "Int", width=60),
		col("Gross", "gross_amount", "Currency", "currency"),
		col("Adjustment", "adjustment_amount", "Currency", "currency"),
		col("Adjustment Reason", "adjustment_reason", width=150),
		col("Amount", "amount", "Currency", "currency"),
		col("Status", "status", width=80),
	]


def data(filters):
	conditions = {
		"transaction_type": "Distribution",
		"product": filters.product,
		"docstatus": 1 if filters.get("submitted_only") else ["<", 2],
	}
	for key in ("period_label", "client"):
		if filters.get(key):
			conditions[key] = filters[key]
	rows = frappe.get_list(
		"Investment Transaction",
		filters=conditions,
		fields=[
			"name",
			"period_label",
			"client",
			"funding_transaction",
			"accrual_start",
			"period_end",
			"days",
			"currency",
			"principal_amount",
			"annual_return_percent",
			"day_count_basis",
			"gross_amount",
			"adjustment_amount",
			"adjustment_reason",
			"amount",
			"docstatus",
		],
		order_by="period_start asc, client asc, accrual_start asc",
	)
	clients = {
		c.name: c
		for c in frappe.get_all(
			"CRM Deal",
			filters={"name": ["in", list({r.client for r in rows}) or [""]]},
			fields=["name", "cif", "client_name"],
		)
	}
	for row in rows:
		client = clients.get(row.client) or {}
		row.cif = client.get("cif")
		row.client_name = client.get("client_name")
		row.status = _("Submitted") if row.docstatus == 1 else _("Draft")
	return rows
