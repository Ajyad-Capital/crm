import frappe
from frappe.tests import IntegrationTestCase


class TestInstall(IntegrationTestCase):
	def test_app_is_installed_after_crm(self):
		apps = frappe.get_installed_apps()
		self.assertIn("ajyad_investment", apps)
		self.assertLess(apps.index("crm"), apps.index("ajyad_investment"))

	def test_module_is_registered(self):
		self.assertEqual(frappe.db.get_value("Module Def", "Ajyad Investment", "app_name"), "ajyad_investment")
