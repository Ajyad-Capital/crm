import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.cif import issue_cif
from ajyad_investment.tests.utils import client, make_person

SETTINGS = "Ajyad CRM Settings"


class TestCIF(IntegrationTestCase):
	def test_issuing_needs_next_cif(self):
		frappe.db.set_single_value(SETTINGS, "next_cif", 0)
		with self.assertRaises(frappe.ValidationError):
			issue_cif()

	def test_issues_in_sequence_and_skips_used_numbers(self):
		frappe.db.set_single_value(SETTINGS, "next_cif", 90001)
		self.assertEqual(issue_cif(), "90001")
		frappe.flags.in_ajyad_import = True
		try:
			client("Individual", [make_person("Dummy F1")], cif="90002").insert()
		finally:
			frappe.flags.in_ajyad_import = False
		self.assertEqual(issue_cif(), "90003")
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "next_cif"), 90004)

	def test_cif_cannot_be_typed_in(self):
		with self.assertRaises(frappe.ValidationError):
			client("Individual", [make_person("Dummy F2")], cif="90100").insert()
		doc = client("Individual", [make_person("Dummy F3")]).insert()
		doc.cif = "90101"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_cif_cannot_change_and_is_unique(self):
		frappe.flags.in_ajyad_import = True
		try:
			doc = client("Individual", [make_person("Dummy F4")], cif="90200").insert()
			with self.assertRaises(frappe.ValidationError):
				client("Individual", [make_person("Dummy F5")], cif="90200").insert()
		finally:
			frappe.flags.in_ajyad_import = False
		doc.cif = "90201"
		with self.assertRaises(frappe.ValidationError):
			doc.save()
