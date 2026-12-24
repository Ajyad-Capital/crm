"""The two calculated columns of the client list (spec 7), stored so the /crm list can show them.

They are copies kept up to date here, not facts users enter:
- client_country: the primary contact's nationality, or the organization's country of incorporation;
- total_commitment: Active subscriptions, one total per currency.
"""

import frappe
from frappe.utils import flt

from ajyad_investment.client_rules import COMPANY_TYPES, PERSON_TYPES

DEAL = "CRM Deal"


def client_country(doc) -> str | None:
	if doc.client_type in COMPANY_TYPES:
		return frappe.db.get_value("CRM Organization", doc.organization, "country_of_incorporation")
	rows = [row for row in doc.get("contacts") or [] if row.contact]
	primary = next((row.contact for row in rows if row.is_primary), rows[0].contact if rows else None)
	return frappe.db.get_value("Contact", primary, "nationality") if primary else None


def total_commitment(client: str) -> str:
	totals = frappe.get_all(
		"Client Subscription",
		filters={"client": client, "status": "Active"},
		fields=["currency", {"SUM": "commitment_amount", "as": "total"}],
		group_by="currency",
		order_by="currency asc",
	)
	return "; ".join(f"{t.currency} {flt(t.total):,.2f}" for t in totals if t.currency)


def set_client_columns(doc, method=None):
	"""CRM Deal validate."""
	if not doc.get("client_type"):
		return
	doc.client_country = client_country(doc)
	doc.total_commitment = total_commitment(doc.name) if not doc.is_new() else ""


def refresh(client: str):
	doc = frappe.get_doc(DEAL, client)
	if doc.client_type:
		frappe.db.set_value(
			DEAL,
			client,
			{"client_country": client_country(doc), "total_commitment": total_commitment(client)},
			update_modified=False,
		)


def on_subscription_change(doc, method=None):
	if doc.client:
		refresh(doc.client)


def on_contact_change(doc, method=None):
	if not doc.has_value_changed("nationality") or doc.is_new():
		return
	for client in frappe.get_all(
		"CRM Contacts",
		filters={"parenttype": DEAL, "parentfield": "contacts", "contact": doc.name},
		pluck="parent",
		distinct=True,
	):
		refresh(client)


def on_organization_change(doc, method=None):
	if doc.has_value_changed("country_of_incorporation") and not doc.is_new():
		for client in frappe.get_all(DEAL, filters={"organization": doc.name}, pluck="name"):
			refresh(client)
