"""Spec 7: the client list's country and total commitment columns, and the /crm default columns."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.currency import get_system_currency
from ajyad_investment.tests.utils import client, company_client, make_person, make_product


def subscribe(deal, product, amount, status="Active"):
	return frappe.get_doc(
		{
			"doctype": "Client Subscription",
			"client": deal,
			"product": product,
			"commitment_amount": amount,
			"subscription_date": "2026-01-01",
			"status": status,
		}
	).insert()


def columns(deal):
	return frappe.db.get_value("CRM Deal", deal, ["client_country", "total_commitment"])


class TestClientCountry(IntegrationTestCase):
	def test_individual_uses_primary_contact_nationality(self):
		person = make_person("Dummy List Person A", nationality="Bahrain")
		deal = client("Individual", [person]).insert()
		self.assertEqual(columns(deal.name)[0], "Bahrain")

	def test_joint_uses_the_primary_holder(self):
		first = make_person("Dummy List Joint A", nationality="Bahrain")
		second = make_person("Dummy List Joint B", nationality="India")
		deal = client("Joint", [first, second], primary=second).insert()
		self.assertEqual(columns(deal.name)[0], "India")

	def test_company_uses_country_of_incorporation(self):
		deal, _ = company_client("List C1")
		frappe.db.set_value("CRM Organization", deal.organization, "country_of_incorporation", "Oman")
		deal.reload()
		deal.save()
		self.assertEqual(columns(deal.name)[0], "Oman")

	def test_changing_nationality_updates_the_client(self):
		person = make_person("Dummy List Person B", nationality="Bahrain")
		deal = client("Individual", [person]).insert()
		contact = frappe.get_doc("Contact", person)
		contact.nationality = "Kuwait"
		contact.save()
		self.assertEqual(columns(deal.name)[0], "Kuwait")

	def test_changing_incorporation_country_updates_the_client(self):
		deal, _ = company_client("List C2")
		org = frappe.get_doc("CRM Organization", deal.organization)
		org.country_of_incorporation = "Qatar"
		org.save()
		self.assertEqual(columns(deal.name)[0], "Qatar")


class TestTotalCommitment(IntegrationTestCase):
	def test_totals_active_subscriptions(self):
		product = make_product("Dummy List Fund A")
		other = make_product("Dummy List Fund A2")
		deal = client("Individual", [make_person("Dummy List Investor A")]).insert()
		self.assertFalse(columns(deal.name)[1])
		subscribe(deal.name, product, 1_000_000)
		subscribe(deal.name, product, 250_000)
		subscribe(deal.name, other, 50_000)
		subscribe(deal.name, product, 999, status="Fully Exited")
		self.assertEqual(columns(deal.name)[1], f"{get_system_currency()} 1,300,000.00")

	def test_status_change_and_delete_update_the_total(self):
		product = make_product("Dummy List Fund B")
		deal = client("Individual", [make_person("Dummy List Investor B")]).insert()
		first = subscribe(deal.name, product, 100_000)
		second = subscribe(deal.name, product, 200_000)
		first.status = "Matured"
		first.save()
		self.assertEqual(columns(deal.name)[1], f"{get_system_currency()} 200,000.00")
		second.delete()
		self.assertFalse(columns(deal.name)[1])

	def test_saving_the_client_keeps_the_total(self):
		product = make_product("Dummy List Fund C")
		deal = client("Individual", [make_person("Dummy List Investor C")]).insert()
		subscribe(deal.name, product, 75_000)
		deal.reload()
		deal.save()
		self.assertEqual(columns(deal.name)[1], f"{get_system_currency()} 75,000.00")


class TestDefaultListColumns(IntegrationTestCase):
	def test_client_list_columns(self):
		from crm.fcrm.doctype.crm_deal.crm_deal import CRMDeal  # noqa: F401

		controller = frappe.get_doc({"doctype": "CRM Deal"}).__class__
		data = controller.default_list_data()
		keys = [c["key"] for c in data["columns"]]
		self.assertEqual(
			keys,
			[
				"cif",
				"client_name",
				"client_type",
				"status",
				"client_country",
				"deal_owner",
				"client_since",
				"total_commitment",
			],
		)
		self.assertTrue(set(keys) <= set(data["rows"]))

	def test_prospect_list_shows_client_type(self):
		controller = frappe.get_doc({"doctype": "CRM Lead"}).__class__
		data = controller.default_list_data()
		self.assertIn("client_type", [c["key"] for c in data["columns"]])
		self.assertIn("client_type", data["rows"])
