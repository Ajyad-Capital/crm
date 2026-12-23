"""Dummy-data helpers for tests. Never use real client data here."""

import frappe


def make_contact(name="Dummy Person A", **kw):
	return frappe.get_doc({"doctype": "Contact", "first_name": name, **kw}).insert()


def make_organization(name="Dummy Org A", contacts=(), **kw):
	org = frappe.get_doc({"doctype": "CRM Organization", "organization_name": name, **kw})
	for contact in contacts:
		org.append("linked_contacts", {"contact": contact})
	return org.insert()
