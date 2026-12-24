"""Add the investment fields to the /crm page layouts (CRM Fields Layout records).

The layouts are site settings an administrator can change in CRM Settings, so each one is
changed only while it has none of our sections: a later edit by an administrator is kept.
"""

import json

import frappe

LAYOUT = "CRM Fields Layout"
MARK = "ajyad_"


def section(name, label, *columns, **kw):
	return {
		"name": MARK + name,
		"label": label,
		"opened": True,
		"columns": [{"name": f"{MARK}{name}_{i}", "fields": list(c)} for i, c in enumerate(columns)],
		**kw,
	}


CLIENT_SECTIONS = [
	section(
		"client",
		"Client",
		("cif", "client_type", "client_name", "client_since"),
		("deal_owner", "client_services_officer", "investor_account_number", "risk_rating"),
		("client_country", "total_commitment", "investing_on_own_behalf", "source_of_funds"),
	),
	section(
		"preferences",
		"Preferences and records",
		("preferred_contact_method", "communication_preference", "statement_frequency"),
		("document_folder", "client_remarks"),
	),
	section("bank_accounts", "Bank Accounts", ("bank_accounts",)),
	section("related_records", "Related Records", ("related_records",), hideLabel=True),
]

# Extra tabs on the Client page, next to the client details tab.
CLIENT_TABS = [
	{
		"name": MARK + "related_parties_tab",
		"label": "Related Parties",
		"sections": [section("related_parties", "Related Parties", ("related_parties_html",), hideLabel=True)],
	}
]
FIRST_TAB_LABEL = {"CRM Deal": "Client Details"}

PROSPECT_SECTIONS = [
	section(
		"prospect",
		"Prospect",
		("client_type", "client_organization"),
		("client_services_officer", "converted_client"),
	),
	section("prospect_contacts", "Contacts", ("contacts",)),
]

CONTACT_SECTIONS = [
	section(
		"identity",
		"Investor Details",
		(
			"full_legal_name",
			"nationality",
			"second_nationality",
			"investor_classification",
			"employment_status",
			"employer",
			"occupation",
		),
	)
]

ORGANIZATION_SECTIONS = [
	section(
		"company",
		"Company Details",
		(
			"trading_name",
			"legal_form",
			"country_of_incorporation",
			"date_of_incorporation",
			"business_activity",
			"is_regulated",
			"regulator",
			"is_listed",
			"stock_exchange",
			"fatca_crs_classification",
		),
	)
]

# CRM's standard Products section holds fields hidden on Clients and Prospects (phase 0, answer 4).
PRODUCT_FIELDS = {"products", "total", "net_total"}


def setup_crm_layouts():
	_tabs_layout("CRM Deal", CLIENT_SECTIONS)
	_extra_tabs("CRM Deal", CLIENT_TABS)
	_tabs_layout("CRM Lead", PROSPECT_SECTIONS)
	_side_panel("Contact", CONTACT_SECTIONS)
	_side_panel("CRM Organization", ORGANIZATION_SECTIONS)


def _has_ours(sections) -> bool:
	return any(str(s.get("name", "")).startswith(MARK) for s in sections)


def _load(doctype, type):
	name = frappe.db.get_value(LAYOUT, {"dt": doctype, "type": type})
	doc = frappe.get_doc(LAYOUT, name) if name else frappe.new_doc(LAYOUT)
	if not name:
		doc.update({"dt": doctype, "type": type})
	return doc, json.loads(doc.layout) if doc.layout else None


def _tabs_layout(doctype, ours):
	from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import get_default_layout

	doc, tabs = _load(doctype, "Data Fields")
	if tabs is None:
		tabs = get_default_layout(doctype)
	if tabs and "sections" not in tabs[0]:
		tabs = [{"name": "first_tab", "sections": tabs}]
	if any(_has_ours(tab.get("sections", [])) for tab in tabs):
		return
	first = tabs[0] if tabs else {"name": "first_tab", "sections": []}
	kept = [
		s
		for s in first.get("sections", [])
		if not any(set(c.get("fields") or []) & PRODUCT_FIELDS for c in s.get("columns", []))
	]
	first["sections"] = [dict(s) for s in ours] + kept
	doc.layout = json.dumps([first, *tabs[1:]])
	doc.save(ignore_permissions=True)


def _extra_tabs(doctype, extra):
	"""Add each of our tabs that the layout lacks. With a second tab, the first needs a label."""
	doc, tabs = _load(doctype, "Data Fields")
	tabs = tabs or []
	names = {t.get("name") for t in tabs}
	missing = [dict(t) for t in extra if t["name"] not in names]
	if not missing or not tabs or "sections" not in tabs[0]:
		return
	if not tabs[0].get("label"):
		tabs[0]["label"] = FIRST_TAB_LABEL.get(doctype, "Details")
	doc.layout = json.dumps(tabs + missing)
	doc.save(ignore_permissions=True)


def _side_panel(doctype, ours):
	doc, sections = _load(doctype, "Side Panel")
	sections = sections or []
	if _has_ours(sections):
		return
	doc.layout = json.dumps(sections + [dict(s) for s in ours])
	doc.save(ignore_permissions=True)
