import frappe
from frappe.tests import IntegrationTestCase


class TestFixtures(IntegrationTestCase):
	def test_document_types_are_shipped(self):
		types = {
			d.name: d
			for d in frappe.get_all(
				"Client Document Type", fields=["name", "applies_to", "has_number", "has_expiry"]
			)
		}
		self.assertEqual(len(types), 15)
		self.assertEqual(
			(types["Passport"].applies_to, types["Passport"].has_number, types["Passport"].has_expiry),
			("Person", 1, 1),
		)
		self.assertEqual(types["CR Certificate"].applies_to, "Company")
		self.assertEqual(types["Subscription Agreement"].applies_to, "Subscription")
		self.assertEqual(types["FATCA / CRS Form"].applies_to, "All")
		self.assertEqual(types["Proof of Address"].has_number, 0)

	def test_restricted_contact_fields_are_permission_level_1(self):
		meta = frappe.get_meta("Contact")
		for fieldname in (
			"date_of_birth",
			"place_of_birth",
			"annual_income_range",
			"net_worth_range",
			"source_of_wealth",
			"us_person",
			"is_pep",
			"pep_details",
			"tax_residencies",
		):
			self.assertEqual(meta.get_field(fieldname).permlevel, 1, fieldname)
		for fieldname in ("full_legal_name", "nationality", "employment_status", "investor_classification"):
			self.assertEqual(meta.get_field(fieldname).permlevel, 0, fieldname)

	def test_organization_fields_exist(self):
		meta = frappe.get_meta("CRM Organization")
		for fieldname in (
			"trading_name",
			"legal_form",
			"country_of_incorporation",
			"date_of_incorporation",
			"business_activity",
			"is_regulated",
			"regulator",
			"is_listed",
			"stock_exchange",
			"annual_revenue_range",
			"fatca_crs_classification",
		):
			self.assertTrue(meta.has_field(fieldname), fieldname)
		self.assertEqual(meta.get_field("tax_residencies").options, "Tax Residency")
		self.assertEqual(meta.get_field("linked_contacts").options, "Organization Contact")

	def test_change_tracking_is_on(self):
		for doctype in ("Contact", "CRM Organization", "Address", "Client Document", "Client Bank"):
			self.assertTrue(frappe.get_meta(doctype).track_changes, doctype)

	def test_compliance_role_is_shipped(self):
		self.assertTrue(frappe.db.exists("Role", "Compliance"))
