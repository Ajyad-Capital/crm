# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, today

from ajyad_investment.currency import ensure_system_currency


class InvestmentProduct(Document):
	def validate(self):
		ensure_system_currency(self)
		if cint(self.day_count_basis) <= 0:
			frappe.throw(_("Day count basis must be a positive number of days."))
		if flt(self.annual_return_percent) < 0:
			frappe.throw(_("Annual return cannot be negative."))
		self.validate_nav_history()

	def validate_nav_history(self):
		"""One NAV per month, more than zero, not in the future. The newest becomes the latest NAV."""
		problems, months = [], set()
		for row in self.get("nav_history") or []:
			label = _("NAV row {0}").format(row.idx)
			if flt(row.nav) <= 0:
				problems.append(_("{0}: the NAV must be more than zero.").format(label))
			if row.nav_date:
				date = getdate(row.nav_date)
				if date > getdate(today()):
					problems.append(_("{0}: the NAV date cannot be in the future.").format(label))
				month = (date.year, date.month)
				if month in months:
					problems.append(_("{0}: there is already a NAV for {1}.").format(label, date.strftime("%B %Y")))
				months.add(month)
		if problems:
			frappe.throw("<br>".join(problems), title=_("NAV history is not valid"))
		rows = sorted(self.get("nav_history") or [], key=lambda r: getdate(r.nav_date))
		for idx, row in enumerate(rows, start=1):
			row.idx = idx
		self.nav_history = rows
		latest = rows[-1] if rows else None
		self.latest_nav = flt(latest.nav) if latest else None
		self.latest_nav_date = latest.nav_date if latest else None

	@staticmethod
	def default_list_data():
		"""Columns of the Products list in /crm, until a user saves their own."""
		columns = [
			{"label": "Product", "type": "Data", "key": "product_name", "width": "16rem"},
			{"label": "Asset Class", "type": "Select", "key": "asset_class", "width": "10rem"},
			{"label": "Status", "type": "Select", "key": "status", "width": "8rem"},
			{"label": "Currency", "type": "Link", "key": "currency", "width": "7rem"},
			{"label": "Annual Return", "type": "Percent", "key": "annual_return_percent", "width": "9rem"},
			{"label": "Latest NAV", "type": "Currency", "key": "latest_nav", "width": "9rem"},
			{"label": "Maturity Date", "type": "Date", "key": "maturity_date", "width": "9rem"},
			{"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"},
		]
		rows = ["name", *(c["key"] for c in columns)]
		return {"columns": columns, "rows": rows}
