"""Dummy-data helpers for tests. Never use real client data here."""

import frappe

from ajyad_investment.currency import get_system_currency


def other_currency():
	"""A currency that is not the system currency, for tests that expect a refusal."""
	return "EUR" if get_system_currency() != "EUR" else "GBP"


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


def bank_account(iban, **kw):
	"""Dummy bank account fields for a client."""
	return {
		"bank_name": "Dummy Bank",
		"bank_country": "Bahrain",
		"account_holder_name": "Dummy Holder",
		"iban": iban,
		"swift_code": "DUMYBHBM",
		"account_currency": "USD",
		**kw,
	}


def make_user(email, roles):
	if not frappe.db.exists("User", email):
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Dummy User", "send_welcome_email": 0}
		)
		user.append_roles(*roles)
		user.insert()
	return email


def add_related_party(client_name, contact, signing_authority="Sole"):
	"""Add a signatory row to a saved client and save it."""
	doc = frappe.get_doc("CRM Deal", client_name)
	doc.append("related_parties", {"contact": contact, "signing_authority": signing_authority})
	doc.save()
	return doc


def company_client(suffix, client_type="Corporate"):
	"""A saved company client with one linked contact, who is its related party (Sole)."""
	person = make_person(f"Dummy Director {suffix}")
	org = make_organization(f"Dummy Company {suffix}", contacts=[person]).name
	doc = client(client_type, organization=org)
	doc.append("related_parties", {"contact": person, "signing_authority": "Sole"})
	doc.insert()
	return doc, person


def make_product(name="Dummy Fund", rate=10, basis=360, **kw):
	if not frappe.db.exists("Investment Product", name):
		frappe.get_doc(
			{
				"doctype": "Investment Product",
				"product_name": name,
				"asset_class": "Real Estate",
				"annual_return_percent": rate,
				"day_count_basis": basis,
				**kw,
			}
		).insert()
	return name


def make_subscription(suffix, product, commitment=1_000_000, status="Active"):
	deal = client("Individual", [make_person(f"Dummy Investor {suffix}")]).insert()
	return frappe.get_doc(
		{
			"doctype": "Client Subscription",
			"client": deal.name,
			"product": product,
			"commitment_amount": commitment,
			"subscription_date": "2026-01-01",
			"status": status,
		}
	).insert()


def deposit(subscription, amount, credit_date, submit=True):
	doc = frappe.get_doc(
		{
			"doctype": "Investment Transaction",
			"subscription": subscription,
			"transaction_type": "Funds Added",
			"transaction_date": credit_date,
			"amount": amount,
		}
	).insert()
	return doc.submit() or doc if submit else doc
