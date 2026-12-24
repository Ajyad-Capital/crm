"""crm.api.get_translations with a fallback language.

CRM asks for the user's language and, if the user has none, gets no translations at all, so the
Prospect and Client labels (spec 7) would not show. Fall back to the system language, then English.
"""

import frappe
from frappe.translate import get_all_translations


@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method (CRM exposes the same)
def get_translations():
	language = None
	if frappe.session.user != "Guest":
		language = frappe.db.get_value("User", frappe.session.user, "language")
	language = language or frappe.db.get_single_value("System Settings", "language") or "en"
	return get_all_translations(language)
