"""One currency for the whole system (spec 5).

Every amount is stored in the currency picked in Frappe's setup wizard (System Settings →
Currency). Products, subscriptions, transactions and the client's bank account all use it, and
the importer refuses any other. Amounts are never converted.
"""

import frappe
from frappe import _

# [ASSUMED] Used when the setup wizard left System Settings → Currency blank.
FALLBACK_CURRENCY = "USD"


def get_system_currency() -> str:
	return frappe.db.get_single_value("System Settings", "currency") or FALLBACK_CURRENCY


def wrong_currency_message(currency: str) -> str:
	return _("Only {0}, the system currency, is used; this record is in {1}.").format(get_system_currency(), currency)


def ensure_system_currency(doc, fieldname: str = "currency"):
	"""Fill a blank currency with the system currency; refuse any other."""
	currency = doc.get(fieldname)
	if not currency:
		doc.set(fieldname, get_system_currency())
	elif currency != get_system_currency():
		frappe.throw(wrong_currency_message(currency), title=_("Wrong currency"))
