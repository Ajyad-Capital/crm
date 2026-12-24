"""Spec 7: the /crm pages show the investment fields, run the Ajyad page scripts, and list
related records with each user's permissions."""

import json

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.crm_layouts import MARK, setup_crm_layouts
from ajyad_investment.form_scripts import SCRIPTS, script_source, sync_form_scripts
from ajyad_investment.tests.utils import (
	client,
	company_client,
	make_person,
	make_product,
	make_user,
)


def layout_fields(doctype, type):
	from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import get_fields_layout

	tabs = get_fields_layout(doctype, type)
	if tabs and "sections" not in tabs[0]:
		tabs = [{"sections": tabs}]
	return [
		f["fieldname"] if isinstance(f, dict) else f
		for tab in tabs
		for s in tab.get("sections", [])
		for c in s.get("columns", [])
		for f in c.get("fields", [])
	]


class TestLayouts(IntegrationTestCase):
	def test_client_page_shows_client_fields_not_products(self):
		fields = layout_fields("CRM Deal", "Data Fields")
		for field in ("cif", "client_type", "client_name", "bank_name", "iban", "swift_code", "related_records", "total_commitment"):
			self.assertIn(field, fields)
		self.assertNotIn("products", fields)
		for field in ("company_description", "industry", "website", "territory", "probability"):
			self.assertNotIn(field, fields)  # CRM's Details section is hidden

	def test_the_old_inner_related_parties_tab_is_removed(self):
		from ajyad_investment.crm_layouts import _remove_old_tabs

		name = frappe.db.get_value("CRM Fields Layout", {"dt": "CRM Deal", "type": "Data Fields"})
		doc = frappe.get_doc("CRM Fields Layout", name)
		original = doc.layout
		self.addCleanup(frappe.db.set_value, "CRM Fields Layout", name, "layout", original)
		tabs = json.loads(original)
		tabs[0]["label"] = "Client Details"
		doc.layout = json.dumps([*tabs, {"name": MARK + "related_parties_tab", "label": "Related Parties", "sections": []}])
		doc.save()
		_remove_old_tabs("CRM Deal")
		after = json.loads(frappe.db.get_value("CRM Fields Layout", name, "layout"))
		self.assertEqual(len(after), len(tabs))
		self.assertNotIn("label", after[0])

	def test_prospect_page_shows_prospect_fields(self):
		fields = layout_fields("CRM Lead", "Data Fields")
		for field in ("client_type", "client_organization", "contacts", "converted_client"):
			self.assertIn(field, fields)

	def test_side_panels_show_no_restricted_contact_fields(self):
		from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import get_sidepanel_sections

		contact = [
			f["fieldname"] if isinstance(f, dict) else f
			for s in get_sidepanel_sections("Contact")
			for c in s.get("columns", [])
			for f in c.get("fields", [])
		]
		self.assertIn("nationality", contact)
		restricted = {f.fieldname for f in frappe.get_meta("Contact").fields if f.permlevel}
		self.assertFalse(restricted & set(contact))

	def test_an_administrators_later_edit_is_kept(self):
		name = frappe.db.get_value("CRM Fields Layout", {"dt": "CRM Lead", "type": "Data Fields"})
		doc = frappe.get_doc("CRM Fields Layout", name)
		self.addCleanup(frappe.db.set_value, "CRM Fields Layout", name, "layout", doc.layout)
		edited = json.loads(doc.layout)
		edited[0]["sections"] = [s for s in edited[0]["sections"] if s["name"] != MARK + "prospect_contacts"]
		doc.layout = json.dumps(edited)
		doc.save()
		setup_crm_layouts()
		self.assertEqual(json.loads(frappe.db.get_value("CRM Fields Layout", name, "layout")), edited)


class TestPageScripts(IntegrationTestCase):
	def test_records_match_the_files(self):
		for name, (doctype, filename) in SCRIPTS.items():
			doc = frappe.get_doc("CRM Form Script", name)
			self.assertEqual((doc.dt, doc.view, doc.enabled), (doctype, "Form", 1))
			self.assertEqual(doc.script, script_source(filename))

	def test_sync_restores_an_edited_script(self):
		frappe.db.set_value("CRM Form Script", "Ajyad Client", {"script": "class CRMDeal {}", "enabled": 0})
		sync_form_scripts()
		doc = frappe.get_doc("CRM Form Script", "Ajyad Client")
		self.assertEqual((doc.enabled, doc.script), (1, script_source("client.js")))


class TestRelatedRecords(IntegrationTestCase):
	def test_lists_documents_only(self):
		from ajyad_investment.client_summary import client_summary

		deal, person = company_client("Records A")
		product = make_product("Dummy Records Fund", currency="USD")
		frappe.get_doc(
			{
				"doctype": "Client Subscription",
				"client": deal.name,
				"product": product,
				"commitment_amount": 10_000,
				"subscription_date": "2026-01-01",
				"status": "Active",
			}
		).insert()
		data = client_summary(deal.name)
		self.assertEqual(list(data), ["documents"])  # related parties and subscriptions have page tabs
		self.assertIsInstance(data["documents"], list)
		self.assertNotIn("document_number", json.dumps(data, default=str))

	def test_needs_read_permission_on_the_client(self):
		from ajyad_investment.client_summary import client_summary

		deal = client("Individual", [make_person("Dummy Records Person")]).insert()
		user = make_user("dummy.records.user@example.com", ["Sales User"])
		frappe.set_user(user)
		try:
			with self.assertRaises(frappe.PermissionError):
				client_summary(deal.name)
		finally:
			frappe.set_user("Administrator")


class TestContactClients(IntegrationTestCase):
	def test_lists_related_party_clients_with_their_names(self):
		from ajyad_investment.overrides.contact import get_linked_deals

		deal, person = company_client("Records B")
		own = client("Individual", [person]).insert()
		rows = {r.name: r for r in get_linked_deals(person)}
		self.assertEqual(set(rows), {deal.name, own.name})
		self.assertEqual(rows[deal.name].organization, deal.client_name)
		self.assertEqual(rows[own.name].cif, own.cif)

	def test_hook_points_crm_at_the_override(self):
		self.assertEqual(
			frappe.get_hooks("override_whitelisted_methods")["crm.api.contact.get_linked_deals"][-1],
			"ajyad_investment.overrides.contact.get_linked_deals",
		)


class TestProductsList(IntegrationTestCase):
	"""The /crm Products page lists investment products through CRM's list API."""

	def test_lists_products_with_their_default_columns(self):
		from crm.api.doc import get_data

		from ajyad_investment.tests.utils import make_product

		name = make_product("Dummy Listed Fund")
		data = get_data(doctype="Investment Product", view={"view_type": "list"}, filters={}, default_filters={},
			order_by="modified desc", page_length=500, page_length_count=500)
		keys = [c["key"] for c in data["columns"]]
		self.assertEqual(keys[:3], ["product_name", "asset_class", "status"])
		self.assertIn(name, [row["name"] for row in data["data"]])


class TestProductPage(IntegrationTestCase):
	def test_side_panel_shows_product_details(self):
		fields = layout_fields("Investment Product", "Side Panel")
		for field in ("asset_class", "status", "currency", "annual_return_percent", "maturity_date"):
			self.assertIn(field, fields)

	def test_lists_subscribed_clients_with_their_cif(self):
		from ajyad_investment.products import get_subscribed_clients
		from ajyad_investment.tests.utils import client, make_person, make_product

		product = make_product("Dummy Page Fund")
		deal = client("Individual", [make_person("Dummy Page Investor")]).insert()
		frappe.get_doc({"doctype": "Client Subscription", "client": deal.name, "product": product,
			"commitment_amount": 50000, "subscription_date": "2026-01-15", "status": "Active"}).insert()
		[row] = get_subscribed_clients(product)
		self.assertEqual((row.client, row.cif, row.commitment_amount), (deal.name, deal.cif, 50000))
		self.assertEqual((row.funds_received, row.balance_to_pay, row.distributions_to_date), (0, 50000, 0))

	def test_amounts_match_the_subscription_record(self):
		from ajyad_investment.products import get_subscribed_clients
		from ajyad_investment.tests.utils import deposit, make_product, make_subscription

		product = make_product("Dummy Page Fund 3")
		sub = make_subscription("Page 3", product, commitment=100000)
		deposit(sub.name, 60000, "2026-02-01")
		deposit(sub.name, 5000, "2026-02-02", submit=False)  # a draft does not count
		[row] = get_subscribed_clients(product)
		doc = frappe.get_doc("Client Subscription", sub.name)
		self.assertEqual((row.funds_received, row.balance_to_pay), (60000, 40000))
		self.assertEqual(
			(row.funds_received, row.balance_to_pay, row.distributions_to_date),
			(doc.funds_received, doc.balance_to_pay, doc.distributions_to_date),
		)

	def test_needs_read_permission_on_the_product(self):
		from ajyad_investment.products import get_subscribed_clients
		from ajyad_investment.tests.utils import make_product

		product = make_product("Dummy Page Fund 2")
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				get_subscribed_clients(product)
		finally:
			frappe.set_user("Administrator")


class TestClientSubscriptionsTab(IntegrationTestCase):
	def test_lists_the_clients_subscriptions_with_amounts(self):
		from ajyad_investment.products import get_client_subscriptions
		from ajyad_investment.tests.utils import deposit, make_product, make_subscription

		product = make_product("Dummy Tab Fund")
		sub = make_subscription("Tab 1", product, commitment=80000)
		deposit(sub.name, 30000, "2026-03-01")
		[row] = get_client_subscriptions(sub.client)
		self.assertEqual((row.product, row.commitment_amount, row.funds_received, row.balance_to_pay), (product, 80000, 30000, 50000))

	def test_needs_read_permission_on_the_client(self):
		from ajyad_investment.products import get_client_subscriptions
		from ajyad_investment.tests.utils import make_product, make_subscription

		sub = make_subscription("Tab 2", make_product("Dummy Tab Fund 2"))
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				get_client_subscriptions(sub.client)
		finally:
			frappe.set_user("Administrator")
