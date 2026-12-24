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
	section(
		"bank_account",
		"Bank Account",
		("bank_name", "bank_country", "account_holder_name", "iban"),
		("swift_code", "account_currency", "primary_account", "bank_verified"),
		("verification_method", "verification_date", "verified_by"),
	),
	section("related_records", "Related Records", ("related_records",), hideLabel=True),
]

# Sections this app added earlier, and the section that now takes each one's place. A section
# mapped to itself is refreshed from its current definition (its fields changed).
OLD_SECTIONS = {MARK + "bank_accounts": MARK + "bank_account", MARK + "bank_account": MARK + "bank_account"}

# The Related Parties tab once added inside the Client details; it is now a page tab in /crm.
OLD_TABS = {MARK + "related_parties_tab": "Client Details"}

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

# The side panel of the /crm Product page. The product name is its record name, shown in the
# panel's header, so it is not edited here.
PRODUCT_SECTIONS = [
	section(
		"product_details",
		"Product Details",
		(
			"asset_class",
			"status",
			"currency",
			"annual_return_percent",
			"day_count_basis",
			"distribution_frequency",
			"issuer",
			"underlying_asset",
			"closing_date",
			"maturity_date",
			"latest_nav",
			"latest_nav_date",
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

# CRM's own sections left out of the Client Data tab (owner's request). Their fields stay on the
# record: the organization and deal owner are still in the side panel and the Client section.
HIDDEN_SECTIONS = {"CRM Deal": {"details_section"}}


def setup_crm_layouts():
	_tabs_layout("CRM Deal", CLIENT_SECTIONS)
	_remove_old_tabs("CRM Deal")
	_swap_sections("CRM Deal", OLD_SECTIONS, CLIENT_SECTIONS)
	_hide_sections("CRM Deal")
	_tabs_layout("CRM Lead", PROSPECT_SECTIONS)
	_side_panel("Contact", CONTACT_SECTIONS)
	_side_panel("CRM Organization", ORGANIZATION_SECTIONS)
	_side_panel("Investment Product", PRODUCT_SECTIONS)
	_refresh_side_panel("Investment Product", PRODUCT_SECTIONS)


def _swap_sections(doctype, old_sections, current):
	"""In a layout set up earlier, put each replaced section's successor in its place."""
	doc, tabs = _load(doctype, "Data Fields")
	if not tabs or "sections" not in tabs[0]:
		return
	by_name = {s["name"]: s for s in current}
	changed = False
	for tab in tabs:
		sections = tab.get("sections", [])
		for i, section in enumerate(sections):
			new = old_sections.get(section.get("name"))
			if new and new in by_name and sections[i] != by_name[new]:
				sections[i] = by_name[new]
				changed = True
	if changed:
		doc.layout = json.dumps(tabs)
		doc.save(ignore_permissions=True)


def _hide_sections(doctype):
	doc, tabs = _load(doctype, "Data Fields")
	hidden = HIDDEN_SECTIONS.get(doctype, set())
	if not tabs or "sections" not in tabs[0] or not hidden:
		return
	changed = False
	for tab in tabs:
		sections = tab.get("sections", [])
		kept = [s for s in sections if s.get("name") not in hidden]
		if len(kept) != len(sections):
			tab["sections"] = kept
			changed = True
	if changed:
		doc.layout = json.dumps(tabs)
		doc.save(ignore_permissions=True)


def _refresh_side_panel(doctype, ours):
	"""Bring this app's side panel sections set up earlier up to date (their fields changed)."""
	doc, sections = _load(doctype, "Side Panel")
	if not sections:
		return
	by_name = {s["name"]: s for s in ours}
	updated = [dict(by_name[s.get("name")]) if s.get("name") in by_name else s for s in sections]
	if updated != sections:
		doc.layout = json.dumps(updated)
		doc.save(ignore_permissions=True)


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


def _remove_old_tabs(doctype):
	"""Take out tabs this app added earlier, and the first-tab label that came with them."""
	doc, tabs = _load(doctype, "Data Fields")
	if not tabs or not any(t.get("name") in OLD_TABS for t in tabs):
		return
	labels = {OLD_TABS[t["name"]] for t in tabs if t.get("name") in OLD_TABS}
	tabs = [t for t in tabs if t.get("name") not in OLD_TABS]
	if len(tabs) == 1 and tabs[0].get("label") in labels:
		tabs[0].pop("label")
	doc.layout = json.dumps(tabs)
	doc.save(ignore_permissions=True)


def _side_panel(doctype, ours):
	doc, sections = _load(doctype, "Side Panel")
	sections = sections or []
	if _has_ours(sections):
		return
	doc.layout = json.dumps(sections + [dict(s) for s in ours])
	doc.save(ignore_permissions=True)
