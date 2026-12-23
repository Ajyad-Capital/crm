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


def dummy_iban(account="00000000000001", bank="DUMY", country="BH"):
	"""A well-formed dummy IBAN with correct check digits. Not a real account."""
	from ajyad_investment.iban import iban_check_digits

	bban = bank + account
	return f"{country}{iban_check_digits(country, bban)}{bban}"


def make_bank(swift="DUMYBHBM", country="Bahrain"):
	if not frappe.db.exists("Client Bank", swift):
		frappe.get_doc(
			{"doctype": "Client Bank", "swift_code": swift, "bank_name": "Dummy Bank", "country": country}
		).insert()
	return swift


def make_user(email, roles):
	if not frappe.db.exists("User", email):
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Dummy User", "send_welcome_email": 0}
		)
		user.append_roles(*roles)
		user.insert()
	return email


def related_party(client_name, contact, roles, **kw):
	return frappe.get_doc(
		{
			"doctype": "Related Party",
			"client": client_name,
			"contact": contact,
			"roles": [{"role": r} for r in roles],
			**kw,
		}
	)


def company_client(suffix, client_type="Corporate"):
	"""A saved company client with one linked contact and one related party."""
	person = make_person(f"Dummy Director {suffix}")
	org = make_organization(f"Dummy Company {suffix}", contacts=[person]).name
	doc = client(client_type, organization=org).insert()
	related_party(doc.name, person, ["Director"]).insert()
	return doc, person
