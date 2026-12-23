import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import make_organization, make_person, prospect

COMPANY_TYPES = ("Corporate", "Trust", "Endowment")


class TestProspectRules(IntegrationTestCase):
	def test_incomplete_prospects_save(self):
		a = make_person("Dummy P1")
		prospect("Individual", [a]).insert()
		prospect("Joint", [a]).insert()  # a second owner can come later
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				org = make_organization(f"Dummy Org P1-{i}").name  # no linked contact yet
				prospect(client_type, organization=org).insert()

	def test_second_contact_on_individual_is_refused(self):
		a, b = make_person("Dummy P2"), make_person("Dummy P3")
		with self.assertRaises(frappe.ValidationError):
			prospect("Individual", [a, b], primary=a).insert()

	def test_same_contact_twice_is_refused(self):
		a = make_person("Dummy P4")
		with self.assertRaises(frappe.ValidationError):
			prospect("Joint", [a, a], primary=a).insert()

	def test_two_primaries_are_refused(self):
		a, b = make_person("Dummy P5"), make_person("Dummy P6")
		doc = prospect("Joint", [a, b])
		for row in doc.contacts:
			row.is_primary = 1
		with self.assertRaises(frappe.ValidationError):
			doc.insert()

	def test_organization_on_a_person_prospect_is_refused(self):
		a = make_person("Dummy P7")
		org = make_organization("Dummy Org P7", contacts=[a]).name
		for client_type in ("Individual", "Joint"):
			with self.subTest(client_type), self.assertRaises(frappe.ValidationError):
				prospect(client_type, [a], organization=org).insert()

	def test_contacts_on_a_company_prospect_are_refused(self):
		a = make_person("Dummy P8")
		org = make_organization("Dummy Org P8", contacts=[a]).name
		for client_type in COMPANY_TYPES:
			with self.subTest(client_type), self.assertRaises(frappe.ValidationError):
				prospect(client_type, [a], organization=org).insert()

	def test_standard_fields_come_from_the_primary_contact(self):
		a = make_person("Dummy P9", email_ids=[{"email_id": "dummy.p9@example.com", "is_primary": 1}])
		doc = prospect("Individual", [a]).insert()
		self.assertEqual(doc.first_name, "Dummy P9")
		self.assertEqual(doc.email, "dummy.p9@example.com")

	def test_company_prospect_takes_the_organization_and_its_first_contact(self):
		a = make_person("Dummy P10")
		org = make_organization("Dummy Org P10", contacts=[a]).name
		doc = prospect("Corporate", organization=org).insert()
		self.assertEqual(doc.organization, org)
		self.assertEqual(doc.first_name, "Dummy P10")

	def test_standard_lead_is_left_alone(self):
		doc = frappe.get_doc({"doctype": "CRM Lead", "first_name": "Dummy Standard Lead"}).insert()
		self.assertFalse(doc.client_type)
