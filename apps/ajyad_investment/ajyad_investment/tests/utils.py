"""Dummy-data helpers for tests. Never use real client data here."""

import frappe


def make_contact(name="Dummy Person A", **kw):
	return frappe.get_doc({"doctype": "Contact", "first_name": name, **kw}).insert()


def make_organization(name="Dummy Org A", contacts=(), **kw):
	org = frappe.get_doc({"doctype": "CRM Organization", "organization_name": name, **kw})
	for contact in contacts:
		org.append("linked_contacts", {"contact": contact})
	return org.insert()


def make_person(name, legal_name=None, **kw):
	return make_contact(name, full_legal_name=legal_name or name, **kw).name


def client(client_type, contacts=(), organization=None, primary=None, **kw):
	"""An unsaved Client. `primary` names the primary contact; with one contact CRM sets it."""
	doc = frappe.get_doc({"doctype": "CRM Deal", "client_type": client_type, "organization": organization, **kw})
	for contact in contacts:
		doc.append("contacts", {"contact": contact, "is_primary": int(contact == primary)})
	return doc


def prospect(client_type, contacts=(), organization=None, primary=None, **kw):
	"""An unsaved Prospect."""
	doc = frappe.get_doc(
		{"doctype": "CRM Lead", "client_type": client_type, "client_organization": organization, **kw}
	)
	for contact in contacts:
		doc.append("contacts", {"contact": contact, "is_primary": int(contact == primary)})
	return doc
