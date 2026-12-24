import frappe
from frappe.tests import IntegrationTestCase
from frappe.translate import get_all_translations

from ajyad_investment.tests.utils import client, make_person, make_user


class TestLabels(IntegrationTestCase):
	def test_leads_show_as_prospects_and_deals_as_clients(self):
		frappe.clear_cache()
		translations = get_all_translations("en")
		for source, shown in (
			("Leads", "Prospects"),
			("Lead", "Prospect"),
			("Deals", "Clients"),
			("Deal", "Client"),
			("Convert to Deal", "Convert to Client"),
			("Deal Owner", "Relationship Manager"),
			("CRM Deal", "Client"),
		):
			with self.subTest(source):
				self.assertEqual(translations.get(source), shown)

	def test_client_form(self):
		meta = frappe.get_meta("CRM Deal")
		self.assertEqual(meta.get_field("deal_owner").label, "Relationship Manager")
		self.assertEqual(meta.title_field, "client_name")
		self.assertTrue(meta.get_field("products_tab").hidden)
		self.assertTrue(frappe.get_meta("CRM Lead").get_field("products_tab").hidden)


class TestPrivateFiles(IntegrationTestCase):
	def attach(self, doctype, name, **kw):
		doc = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": "dummy.txt",
				"content": b"dummy",
				"attached_to_doctype": doctype,
				"attached_to_name": name,
				"is_private": 0,
				**kw,
			}
		).insert()
		# A rollback leaves the file on disk; deleting the record removes it.
		self.addCleanup(frappe.delete_doc, "File", doc.name, force=True, ignore_permissions=True)
		return doc

	def test_files_on_client_records_are_private(self):
		deal = client("Individual", [make_person("Dummy File F1")]).insert()
		name = self.attach("CRM Deal", deal.name).name
		is_private, file_url = frappe.db.get_value("File", name, ["is_private", "file_url"])
		self.assertTrue(is_private)
		self.assertTrue(file_url.startswith("/private/files/"))

	def test_contact_photo_may_stay_public(self):
		contact = make_person("Dummy File F2")
		self.assertFalse(self.attach("Contact", contact, attached_to_field="image").is_private)


class TestLabelsWithoutLanguage(IntegrationTestCase):
	def test_users_with_no_language_get_the_labels(self):
		from ajyad_investment.overrides.translations import get_translations

		user = make_user("dummy.nolang.user@example.com", ["Sales User"])
		frappe.db.set_value("User", user, "language", None)
		frappe.set_user(user)
		try:
			self.assertEqual(get_translations().get("Deals"), "Clients")
		finally:
			frappe.set_user("Administrator")

	def test_crm_endpoint_is_overridden(self):
		self.assertEqual(
			frappe.get_hooks("override_whitelisted_methods")["crm.api.get_translations"][-1],
			"ajyad_investment.overrides.translations.get_translations",
		)
