# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from ajyad_investment.currency import ensure_system_currency
from ajyad_investment.distributions import transaction_total


class ClientSubscription(Document):
	# Calculated, not stored (spec 3.8).
	@property
	def funds_received(self):
		return transaction_total(self.name, "Funds Added") if not self.is_new() else 0

	@property
	def balance_to_pay(self):
		return flt(self.commitment_amount) - flt(self.funds_received)

	@property
	def distributions_to_date(self):
		return transaction_total(self.name, "Distribution") if not self.is_new() else 0

	def validate(self):
		ensure_system_currency(self)
		if not frappe.db.get_value("CRM Deal", self.client, "client_type"):
			frappe.throw(_("Subscriptions belong to clients; this deal has no client type."))
		if flt(self.commitment_amount) <= 0:
			frappe.throw(_("Commitment must be more than zero."))
		if flt(self.commitment_amount) < flt(self.funds_received):
			frappe.throw(_("Commitment cannot be less than the funds already received."))
