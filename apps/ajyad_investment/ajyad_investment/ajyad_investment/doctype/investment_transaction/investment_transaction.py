# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate

from ajyad_investment.currency import ensure_system_currency
from ajyad_investment.distributions import accrual, gross_distribution, overlapping_distributions

FUNDS_ADDED = "Funds Added"
DISTRIBUTION = "Distribution"
DISTRIBUTION_FIELDS = (
	"period_label",
	"period_start",
	"period_end",
	"funding_transaction",
	"annual_return_percent",
	"day_count_basis",
	"principal_amount",
	"accrual_start",
	"days",
	"gross_amount",
	"adjustment_amount",
	"adjustment_reason",
)
# Copied from the product at generation and frozen after (spec 6).
FROZEN_FIELDS = ("funding_transaction", "period_start", "period_end", "annual_return_percent", "day_count_basis")


class InvestmentTransaction(Document):
	def validate(self):
		ensure_system_currency(self)
		before = self.get_doc_before_save()
		if before and before.transaction_type != self.transaction_type:
			frappe.throw(_("The transaction type cannot change."))

		if self.transaction_type == FUNDS_ADDED:
			self.validate_funds_added()
		else:
			self.validate_distribution(before)

	def before_submit(self):
		if self.transaction_type == FUNDS_ADDED:
			self.check_commitment()
		elif not (frappe.flags.ajyad_submitting_distributions or self.amended_from):
			frappe.throw(_("Distributions are submitted together for a product and period."))

	# ------------------------------------------------------------ funds added

	def validate_funds_added(self):
		for fieldname in DISTRIBUTION_FIELDS:
			self.set(fieldname, None)
		if flt(self.amount) <= 0:
			frappe.throw(_("The amount must be more than zero."))

	def check_commitment(self):
		"""Submitted deposits cannot total more than the commitment (spec 5)."""
		# Lock the subscription so two deposits submitted at once are counted one after the other.
		commitment = frappe.db.get_value(
			"Client Subscription", self.subscription, "commitment_amount", for_update=True
		)
		received = frappe.get_all(
			"Investment Transaction",
			filters={
				"subscription": self.subscription,
				"transaction_type": FUNDS_ADDED,
				"docstatus": 1,
				"name": ["!=", self.name],
			},
			pluck="amount",
		)
		if sum(flt(a) for a in received) + flt(self.amount) > flt(commitment) + 0.005:
			frappe.throw(_("Deposits would total more than the subscription's commitment."))

	# ------------------------------------------------------------ distributions

	def validate_distribution(self, before):
		if self.is_new() and not (frappe.flags.ajyad_generating_distribution or self.amended_from):
			frappe.throw(_("Distributions are generated from the product, not typed in."))
		if before:
			changed = [f for f in FROZEN_FIELDS if self.has_value_changed(f)]
			if changed:
				frappe.throw(_("A distribution's period, deposit, rate and basis cannot change."))

		deposit = frappe.db.get_value(
			"Investment Transaction",
			self.funding_transaction,
			["subscription", "transaction_type", "transaction_date", "amount", "docstatus"],
			as_dict=True,
		)
		if not deposit or deposit.transaction_type != FUNDS_ADDED or deposit.subscription != self.subscription:
			frappe.throw(_("A distribution must come from a deposit on the same subscription."))
		if deposit.docstatus != 1:
			frappe.throw(_("The deposit this distribution comes from is not submitted."))
		if getdate(self.period_start) > getdate(self.period_end):
			frappe.throw(_("The period must start on or before its end."))
		if getdate(deposit.transaction_date) > getdate(self.period_end):
			frappe.throw(_("The deposit was credited after the period end."))
		if cint(self.day_count_basis) <= 0:
			frappe.throw(_("Day count basis must be a positive number of days."))
		if overlapping_distributions(self.funding_transaction, self.period_start, self.period_end, exclude=self.name):
			frappe.throw(_("This deposit already has a distribution for an overlapping period."))

		# Always computed, never typed: only the adjustment can be entered.
		self.principal_amount = deposit.amount
		self.accrual_start, self.days = accrual(deposit.transaction_date, self.period_start, self.period_end)
		self.gross_amount = gross_distribution(
			self.principal_amount, self.annual_return_percent, self.days, self.day_count_basis
		)
		self.adjustment_amount = flt(self.adjustment_amount, 2)
		self.adjustment_reason = (self.adjustment_reason or "").strip()
		if self.adjustment_amount and not self.adjustment_reason:
			frappe.throw(_("An adjustment needs a reason."))
		self.amount = flt(self.gross_amount + self.adjustment_amount, 2)
		self.transaction_date = self.period_end
