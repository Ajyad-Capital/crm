"""Distributions (spec section 6).

For each submitted deposit credited on or before the period end, on an Active subscription:

    accrual_start = later of (deposit credit date, period_start)
    days          = period_end - accrual_start        (not inclusive)
    gross         = principal x annual_return_percent / 100 x days / day_count_basis, to 2 decimals
    amount        = gross + adjustment_amount
"""

from decimal import ROUND_HALF_UP, Decimal

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate

TRANSACTION = "Investment Transaction"
SAVEPOINT = "ajyad_distributions"


def accrual(credit_date, period_start, period_end) -> tuple:
	start = max(getdate(credit_date), getdate(period_start))
	return start, date_diff(period_end, start)


def gross_distribution(principal, annual_return_percent, days, day_count_basis) -> float:
	gross = (
		Decimal(str(principal))
		* Decimal(str(annual_return_percent))
		/ Decimal(100)
		* Decimal(int(days))
		/ Decimal(int(day_count_basis))
	)
	return float(gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def transaction_total(subscription: str, transaction_type: str) -> float:
	total = frappe.get_all(
		TRANSACTION,
		filters={"subscription": subscription, "transaction_type": transaction_type, "docstatus": 1},
		fields=[{"SUM": "amount", "as": "total"}],
	)
	return flt(total[0].total) if total else 0


def overlapping_distributions(funding_transaction, period_start, period_end, exclude=None) -> list[str]:
	"""Draft or submitted distributions of the same deposit whose period overlaps this one."""
	filters = {
		"transaction_type": "Distribution",
		"funding_transaction": funding_transaction,
		"docstatus": ["<", 2],
		"period_start": ["<=", period_end],
		"period_end": [">=", period_start],
	}
	if exclude:
		filters["name"] = ["!=", exclude]
	return frappe.get_all(TRANSACTION, filters=filters, pluck="name")


def deposits_for(product: str, period_end) -> list[dict]:
	subscriptions = frappe.get_all(
		"Client Subscription", filters={"product": product, "status": "Active"}, pluck="name"
	)
	if not subscriptions:
		return []
	return frappe.get_all(
		TRANSACTION,
		filters={
			"subscription": ["in", subscriptions],
			"transaction_type": "Funds Added",
			"docstatus": 1,
			"transaction_date": ["<=", period_end],
		},
		fields=["name", "subscription"],
		order_by="transaction_date asc, name asc",
	)


@frappe.whitelist()
def generate_distributions(product: str, period_label: str, period_start: str, period_end: str) -> list[str]:
	"""Create one draft Distribution per deposit, with the product's rate and basis frozen on it."""
	if not frappe.has_permission(TRANSACTION, "create"):
		frappe.throw(_("Not allowed to generate distributions."), frappe.PermissionError)
	frappe.get_doc("Investment Product", product).check_permission("read")
	if not (period_label or "").strip():
		frappe.throw(_("Enter a period label, for example Q1 2026."))
	if getdate(period_start) > getdate(period_end):
		frappe.throw(_("The period must start on or before its end."))

	deposits = deposits_for(product, period_end)
	if not deposits:
		frappe.throw(_("No submitted deposits on active subscriptions of this product by the period end."))
	clashes = [d.name for d in deposits if overlapping_distributions(d.name, period_start, period_end)]
	if clashes:
		frappe.throw(
			_("These deposits already have a distribution for an overlapping period: {0}").format(
				", ".join(clashes)
			)
		)

	rate, basis = frappe.db.get_value("Investment Product", product, ["annual_return_percent", "day_count_basis"])
	frappe.db.savepoint(SAVEPOINT)
	frappe.flags.ajyad_generating_distribution = True
	try:
		return [
			frappe.get_doc(
				{
					"doctype": TRANSACTION,
					"subscription": d.subscription,
					"transaction_type": "Distribution",
					"funding_transaction": d.name,
					"period_label": period_label.strip(),
					"period_start": period_start,
					"period_end": period_end,
					"transaction_date": period_end,
					"annual_return_percent": rate,
					"day_count_basis": basis,
					"amount": 0,
				}
			)
			.insert()
			.name
			for d in deposits
		]
	except Exception:
		frappe.db.rollback(save_point=SAVEPOINT)
		raise
	finally:
		frappe.flags.ajyad_generating_distribution = False


def run_filters(product, period_label, docstatus):
	return {
		"product": product,
		"transaction_type": "Distribution",
		"period_label": period_label,
		"docstatus": docstatus,
	}


@frappe.whitelist()
def get_distribution_run(product: str, period_label: str) -> dict:
	"""The drafts and submitted distributions of one product and period, with totals, for review."""
	fields = [
		"name",
		"client",
		"subscription",
		"funding_transaction",
		"principal_amount",
		"accrual_start",
		"days",
		"gross_amount",
		"adjustment_amount",
		"adjustment_reason",
		"amount",
		"docstatus",
	]
	rows = frappe.get_list(
		TRANSACTION,
		filters=run_filters(product, period_label, ["<", 2]),
		fields=fields,
		order_by="client asc, accrual_start asc",
	)
	totals = {f: sum(flt(r[f]) for r in rows) for f in ("principal_amount", "gross_amount", "adjustment_amount", "amount")}
	return {"rows": rows, "totals": totals}


@frappe.whitelist()
def submit_distributions(product: str, period_label: str) -> int:
	"""Submit every draft of one product and period together. If one fails, none is submitted."""
	if not frappe.has_permission(TRANSACTION, "submit"):
		frappe.throw(_("Not allowed to submit distributions."), frappe.PermissionError)
	drafts = frappe.get_all(
		TRANSACTION, filters=run_filters(product, period_label, 0), pluck="name", order_by="creation asc, name asc"
	)
	if not drafts:
		frappe.throw(_("There are no draft distributions for this product and period."))

	frappe.db.savepoint(SAVEPOINT)
	frappe.flags.ajyad_submitting_distributions = True
	try:
		for name in drafts:
			frappe.get_doc(TRANSACTION, name).submit()
	except Exception:
		frappe.db.rollback(save_point=SAVEPOINT)
		raise
	finally:
		frappe.flags.ajyad_submitting_distributions = False
	return len(drafts)


@frappe.whitelist()
def product_overview(product: str) -> dict:
	"""For the Product page: subscribers, amounts raised, and distributions by period."""
	frappe.get_doc("Investment Product", product).check_permission("read")
	subscriptions = frappe.get_list(
		"Client Subscription",
		filters={"product": product},
		fields=["client", "commitment_amount", "status"],
	)
	active = [s for s in subscriptions if s.status == "Active"]
	funds = frappe.get_list(
		TRANSACTION,
		filters={"product": product, "transaction_type": "Funds Added", "docstatus": 1},
		fields=[{"SUM": "amount", "as": "total"}],
	)
	periods = frappe.get_list(
		TRANSACTION,
		filters={"product": product, "transaction_type": "Distribution", "docstatus": ["<", 2]},
		fields=[
			"period_label",
			"period_start",
			"period_end",
			"docstatus",
			{"COUNT": "name", "as": "count"},
			{"SUM": "amount", "as": "amount"},
		],
		group_by="period_label, period_start, period_end, docstatus",
		order_by="period_start desc",
	)
	return {
		"subscribers": len({s.client for s in active}),
		"total_commitment": sum(flt(s.commitment_amount) for s in active),
		"funds_received": flt(funds[0].total) if funds else 0,
		"periods": periods,
	}
