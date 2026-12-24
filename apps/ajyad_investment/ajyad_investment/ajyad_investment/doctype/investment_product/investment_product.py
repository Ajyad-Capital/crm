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

	@staticmethod
	def default_list_data():
		"""Columns of the Products list in /crm, until a user saves their own."""
		columns = [
			{"label": "Product", "type": "Data", "key": "product_name", "width": "16rem"},
			{"label": "Asset Class", "type": "Select", "key": "asset_class", "width": "10rem"},
			{"label": "Status", "type": "Select", "key": "status", "width": "8rem"},
			{"label": "Currency", "type": "Link", "key": "currency", "width": "7rem"},
			{"label": "Annual Return", "type": "Percent", "key": "annual_return_percent", "width": "9rem"},
			{"label": "Maturity Date", "type": "Date", "key": "maturity_date", "width": "9rem"},
			{"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"},
		]
		rows = ["name", *(c["key"] for c in columns)]
		return {"columns": columns, "rows": rows}
