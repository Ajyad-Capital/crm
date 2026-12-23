import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import client, company_client, make_person, related_party


class TestRelatedParty(IntegrationTestCase):
	def test_needs_a_role_and_no_repeated_role(self):
		doc, _person = company_client("R1")
		other = make_person("Dummy R1 B")
		with self.assertRaises(frappe.ValidationError):
			related_party(doc.name, other, []).insert()
		with self.assertRaises(frappe.ValidationError):
			related_party(doc.name, other, ["Director", "Director"]).insert()

	def test_one_record_per_contact_per_client(self):
		doc, person = company_client("R2")
		with self.assertRaises(frappe.ValidationError):
			related_party(doc.name, person, ["UBO"]).insert()

	def test_ownership_is_from_0_to_100(self):
		doc, _person = company_client("R3")
		for value in (-1, 100.5):
			with self.subTest(value), self.assertRaises(frappe.ValidationError):
				related_party(doc.name, make_person(f"Dummy R3 {value}"), ["UBO"], ownership_percent=value).insert()
		related_party(doc.name, make_person("Dummy R3 ok"), ["UBO"], ownership_percent=100).insert()

	def test_shareholder_ownership_cannot_total_more_than_100(self):
		doc, _person = company_client("R4")
		related_party(doc.name, make_person("Dummy R4 A"), ["Shareholder"], ownership_percent=60).insert()
		related_party(doc.name, make_person("Dummy R4 B"), ["UBO"], ownership_percent=60).insert()  # UBO not summed
		with self.assertRaises(frappe.ValidationError):
			related_party(doc.name, make_person("Dummy R4 C"), ["Shareholder", "UBO"], ownership_percent=50).insert()
		related_party(doc.name, make_person("Dummy R4 D"), ["Shareholder"], ownership_percent=40).insert()

	def test_signatory_needs_signing_authority(self):
		doc, _person = company_client("R5")
		for authority in (None, "N/A"):
			with self.subTest(authority), self.assertRaises(frappe.ValidationError):
				related_party(
					doc.name, make_person(f"Dummy R5 {authority}"), ["Authorised Signatory"], signing_authority=authority
				).insert()
		related_party(doc.name, make_person("Dummy R5 ok"), ["Authorised Signatory"], signing_authority="Sole").insert()

	def test_company_client_keeps_at_least_one_related_party(self):
		for i, client_type in enumerate(("Corporate", "Trust", "Endowment")):
			with self.subTest(client_type):
				doc, person = company_client(f"R6-{i}", client_type)
				only = frappe.get_value("Related Party", {"client": doc.name}, "name")
				with self.assertRaises(frappe.ValidationError):
					frappe.delete_doc("Related Party", only)
				related_party(doc.name, make_person(f"Dummy R6-{i} B"), ["UBO"]).insert()
				frappe.delete_doc("Related Party", only)

	def test_client_not_investing_on_own_behalf_needs_a_ubo(self):
		a = make_person("Dummy R7")
		doc = client("Individual", [a]).insert()
		doc.investing_on_own_behalf = "No"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

		doc.reload()
		ubo = related_party(doc.name, make_person("Dummy R7 UBO"), ["UBO"]).insert()
		doc.investing_on_own_behalf = "No"
		doc.save()

		ubo.reload()
		ubo.set("roles", [{"role": "Director"}])
		with self.assertRaises(frappe.ValidationError):
			ubo.save()
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Related Party", ubo.name)
