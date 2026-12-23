from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.conversion import convert_to_client
from ajyad_investment.tests.utils import make_organization, make_person, prospect

SETTINGS = "Ajyad CRM Settings"
COMPANY_TYPES = ("Corporate", "Trust", "Endowment")


def counts():
	return frappe.db.count("Contact"), frappe.db.count("CRM Organization")


class TestConversion(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.db.set_single_value(SETTINGS, "next_cif", 95001)

	def test_individual_keeps_its_contact_and_gets_a_cif(self):
		a = make_person("Dummy V1", "Dummy Legal V1")
		lead = prospect("Individual", [a]).insert()
		before = counts()
		next_cif = frappe.db.get_single_value(SETTINGS, "next_cif")

		name = convert_to_client(lead.name)

		deal = frappe.get_doc("CRM Deal", name)
		self.assertEqual([r.contact for r in deal.contacts], [a])
		self.assertFalse(deal.organization)
		self.assertEqual(deal.cif, str(next_cif))
		self.assertEqual(deal.client_name, "Dummy Legal V1")
		self.assertEqual(deal.status, "Active")
		self.assertEqual(counts(), before)  # no duplicate contact or organization
		self.assertEqual(frappe.db.get_value("CRM Lead", lead.name, "converted_client"), name)

	def test_joint_keeps_its_contacts_and_primary(self):
		a, b = make_person("Dummy V2"), make_person("Dummy V3")
		lead = prospect("Joint", [a, b], primary=b).insert()
		before = counts()
		deal = frappe.get_doc("CRM Deal", convert_to_client(lead.name))
		self.assertEqual({r.contact for r in deal.contacts}, {a, b})
		self.assertEqual([r.contact for r in deal.contacts if r.is_primary], [b])
		self.assertEqual(counts(), before)

	def test_company_keeps_its_organization_and_creates_related_parties(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				director, owner = make_person(f"Dummy V4-{i}"), make_person(f"Dummy V5-{i}")
				org = make_organization(f"Dummy Org V4-{i}", contacts=[director, owner]).name
				lead = prospect(client_type, organization=org).insert()
				before = counts()

				name = convert_to_client(
					lead.name,
					[
						{"contact": director, "roles": ["Director", "Authorised Signatory"], "signing_authority": "Sole"},
						{"contact": owner, "roles": ["Shareholder", "UBO"], "ownership_percent": 100},
					],
				)

				deal = frappe.get_doc("CRM Deal", name)
				self.assertEqual(deal.organization, org)
				self.assertEqual(deal.contacts, [])
				self.assertEqual(deal.client_name, org)
				self.assertEqual(counts(), before)
				parties = frappe.get_all("Related Party", {"client": name}, pluck="contact")
				self.assertEqual(set(parties), {director, owner})

	def test_company_without_related_party_cannot_convert(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				person = make_person(f"Dummy V6-{i}")
				org = make_organization(f"Dummy Org V6-{i}", contacts=[person]).name
				lead = prospect(client_type, organization=org).insert()
				with self.assertRaises(frappe.ValidationError):
					convert_to_client(lead.name)
				self.assertFalse(frappe.db.exists("CRM Deal", {"lead": lead.name}))

	def test_all_problems_are_listed_together(self):
		a = make_person("Dummy V7")
		lead = prospect("Joint", [a]).insert()
		frappe.db.set_value("CRM Lead", lead.name, "organization", "Dummy Employer Text")
		with self.assertRaises(frappe.ValidationError) as ctx:
			convert_to_client(lead.name, [{"contact": a, "roles": []}])
		message = str(ctx.exception)
		self.assertIn("at least two contacts", message)
		self.assertIn("Organization text", message)
		self.assertIn("at least one role", message)

	def test_already_converted_is_refused(self):
		lead = prospect("Individual", [make_person("Dummy V8")]).insert()
		convert_to_client(lead.name)
		with self.assertRaises(frappe.ValidationError):
			convert_to_client(lead.name)

	def test_failed_conversion_saves_nothing(self):
		director = make_person("Dummy V9")
		org = make_organization("Dummy Org V9", contacts=[director]).name
		lead = prospect("Corporate", organization=org).insert()
		next_cif = frappe.db.get_single_value(SETTINGS, "next_cif")
		status = frappe.db.get_value("CRM Lead", lead.name, "status")

		# Fail at the very last step, after the client and its related party were created.
		with (
			patch("ajyad_investment.conversion.client_minimum_problems", return_value=["Dummy failure"]),
			self.assertRaises(frappe.ValidationError),
		):
			convert_to_client(lead.name, [{"contact": director, "roles": ["Director"]}])

		self.assertFalse(frappe.db.exists("CRM Deal", {"lead": lead.name}))
		self.assertFalse(frappe.db.exists("Related Party", {"contact": director}))
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "next_cif"), next_cif)
		self.assertEqual(
			frappe.db.get_value("CRM Lead", lead.name, ["converted", "converted_client", "status"]),
			(0, None, status),
		)

	def test_standard_convert_to_deal_is_refused_for_a_typed_prospect(self):
		from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal

		a = make_person("Dummy V10")
		lead = prospect("Individual", [a]).insert()
		with self.assertRaises(frappe.ValidationError):
			convert_to_deal(lead=lead.name, existing_contact=a)

	def test_standard_lead_still_converts_with_crm(self):
		from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal

		lead = frappe.get_doc({"doctype": "CRM Lead", "first_name": "Dummy Standard V11"}).insert()
		self.assertTrue(convert_to_deal(lead=lead.name))

	def test_converted_prospect_is_read_only(self):
		lead = prospect("Individual", [make_person("Dummy V12")]).insert()
		convert_to_client(lead.name)
		lead.reload()
		lead.client_services_officer = "Administrator"
		with self.assertRaises(frappe.ValidationError):
			lead.save()
