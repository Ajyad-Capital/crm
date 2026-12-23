# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class InvestmentProduct(Document):
	def validate(self):
		if cint(self.day_count_basis) <= 0:
			frappe.throw(_("Day count basis must be a positive number of days."))
		if flt(self.annual_return_percent) < 0:
			frappe.throw(_("Annual return cannot be negative."))
