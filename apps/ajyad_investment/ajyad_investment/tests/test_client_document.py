import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ajyad_investment.ajyad_investment.doctype.client_document.client_document import (
	mark_expired_documents,
)
from ajyad_investment.tests.utils import make_contact, make_organization


def make_document(document_type, **kw):
	return frappe.get_doc({"doctype": "Client Document", "document_type": document_type, **kw}).insert()


class TestClientDocument(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.contact = make_contact("Dummy Person D").name
		cls.organization = make_organization("Dummy Org D").name

	def test_person_document_needs_a_contact(self):
		with self.assertRaises(frappe.MandatoryError):
			make_document("Passport", organization=self.organization)
		make_document("Passport", contact=self.contact)

	def test_company_document_needs_an_organization(self):
		with self.assertRaises(frappe.MandatoryError):
			make_document("CR Certificate", contact=self.contact)
		make_document("CR Certificate", organization=self.organization)

	def test_subscription_document_needs_a_subscription(self):
		from ajyad_investment.tests.utils import make_product, make_subscription

		with self.assertRaises(frappe.MandatoryError):
			make_document("Subscription Agreement", contact=self.contact)
		subscription = make_subscription("D1", make_product("Dummy Fund D1")).name
		make_document("Subscription Agreement", subscription=subscription)

	def test_all_document_needs_some_link(self):
		with self.assertRaises(frappe.MandatoryError):
			make_document("FATCA / CRS Form")
		make_document("FATCA / CRS Form", organization=self.organization)

	def test_file_must_be_private(self):
		with self.assertRaises(frappe.ValidationError):
			make_document("Passport", contact=self.contact, file="/files/dummy-passport.png")
		make_document("Passport", contact=self.contact, file="/private/files/dummy-passport.png")

	def test_daily_job_expires_only_valid_documents_past_expiry(self):
		past = add_days(today(), -1)
		expired = make_document("Passport", contact=self.contact, status="Valid", expiry_date=past)
		current = make_document("Passport", contact=self.contact, status="Valid", expiry_date=today())
		pending = make_document("Passport", contact=self.contact, status="Pending", expiry_date=past)

		mark_expired_documents()

		self.assertEqual(frappe.db.get_value("Client Document", expired.name, "status"), "Expired")
		self.assertEqual(frappe.db.get_value("Client Document", current.name, "status"), "Valid")
		self.assertEqual(frappe.db.get_value("Client Document", pending.name, "status"), "Pending")
