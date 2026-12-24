"""The made-up demo data stays in step with the importer."""

import tempfile

from frappe.tests import IntegrationTestCase

from ajyad_investment import demo
from ajyad_investment.importer import run


class TestDemoData(IntegrationTestCase):
	def test_demo_workbook_imports_without_errors_or_warnings(self):
		demo.make_products()
		with tempfile.TemporaryDirectory() as folder:
			result = run(**demo.build(folder), dry_run=True)
		self.assertEqual(result["errors"], [])
		self.assertEqual(result["warnings"], [])
		self.assertEqual(result["counts"].get("CRM Deal: created", 0) + result["counts"].get("CRM Deal: updated", 0), len(demo.MIX))

	def test_every_name_is_marked_dummy_and_every_email_is_example(self):
		tabs, _deposits = demo.rows()
		for row in tabs["Client Master"]:
			self.assertIn("Dummy", row["C"])
		for tab, column in (("Individual Details", "V"), ("Related Parties", "L"), ("Corporate Details", "P")):
			for row in tabs[tab]:
				self.assertTrue(row[column].endswith("@example.com"), row[column])
