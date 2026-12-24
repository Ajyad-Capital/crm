"""Section 8: each role is tested for what it can and cannot do and see."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.permissions import exempt_compliance_from_crm_visibility
from ajyad_investment.tests.utils import client, dummy_iban, make_bank, make_person, make_user

SM = "dummy.system.manager@example.com"
MGR = "dummy.sales.manager@example.com"
SU = "dummy.sales.user@example.com"
CO = "dummy.compliance.officer@example.com"

# (doctype, ptype): which of SM, MGR, SU, CO may do it
EXPECTED = {
	("CRM Lead", "create"): {SM, MGR, SU},
	("CRM Lead", "delete"): {SM, MGR},
	("CRM Lead", "read"): {SM, MGR, SU, CO},
	("CRM Deal", "create"): {SM, MGR, SU},
	("CRM Deal", "write"): {SM, MGR, SU, CO},
	("CRM Deal", "delete"): {SM, MGR},
	("Contact", "write"): {SM, MGR, SU, CO},
	("Contact", "delete"): {SM, MGR},
	("CRM Organization", "create"): {SM, MGR, SU},
	("CRM Organization", "delete"): {SM, MGR},
	("Related Party", "create"): {SM, MGR, SU},
	("Related Party", "delete"): {SM, MGR},
	("Client Subscription", "create"): {SM, MGR, SU},
	("Client Subscription", "read"): {SM, MGR, SU, CO},
	("Investment Product", "create"): {SM, MGR},
	("Investment Product", "read"): {SM, MGR, SU, CO},
	("Investment Transaction", "read"): {SM, MGR, SU, CO},
	("Investment Transaction", "create"): {SM, MGR},
	("Investment Transaction", "submit"): {SM, MGR},
	("Client Document", "create"): {SM, MGR, CO},
	("Client Document", "write"): {SM, MGR, CO},
	("Client Document", "read"): {SM, MGR, SU, CO},
	("Client Document Type", "write"): {SM},
	("Client Bank", "create"): {SM, MGR, SU},
	("Ajyad CRM Settings", "read"): {SM},
}


class TestRolePermissions(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		exempt_compliance_from_crm_visibility()
		make_user(SM, ["System Manager"])
		make_user(MGR, ["Sales Manager"])
		make_user(SU, ["Sales User"])
		make_user(CO, ["Compliance"])

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_role_matrix(self):
		for (doctype, ptype), allowed in EXPECTED.items():
			for user in (SM, MGR, SU, CO):
				with self.subTest(doctype=doctype, ptype=ptype, user=user):
					self.assertEqual(
						bool(frappe.has_permission(doctype, ptype, user=user)), user in allowed
					)

	def test_restricted_contact_fields(self):
		contact = make_person("Dummy Perm C1", date_of_birth="1980-01-01", is_pep="No")
		for user, sees in ((SM, True), (CO, True), (MGR, False), (SU, False)):
			with self.subTest(user=user):
				frappe.set_user(user)
				doc = frappe.get_doc("Contact", contact)
				doc.apply_fieldlevel_read_permissions()
				self.assertEqual(bool(doc.get("date_of_birth")), sees)
				self.assertEqual(bool(doc.get("is_pep")), sees)

	def test_document_number_is_masked_for_sales_user(self):
		contact = make_person("Dummy Perm C2")
		name = frappe.get_doc(
			{"doctype": "Client Document", "document_type": "Passport", "contact": contact, "document_number": "DUMMY12345"}
		).insert().name
		for user, visible in ((SM, True), (MGR, True), (CO, True), (SU, False)):
			with self.subTest(user=user):
				frappe.set_user(user)
				doc = frappe.get_doc("Client Document", name)
				doc.apply_fieldlevel_read_permissions()
				self.assertEqual(doc.document_number == "DUMMY12345", visible)

	def test_iban_is_masked_for_sales_user(self):
		iban = dummy_iban("00000000000901")
		deal = client("Individual", [make_person("Dummy Perm C3")], deal_owner=SU)
		deal.append("bank_accounts", {"bank": make_bank(), "iban": iban, "currency": "USD"})
		deal.insert()
		for user, visible in ((MGR, True), (CO, True), (SU, False)):
			with self.subTest(user=user):
				frappe.set_user(user)
				doc = frappe.get_doc("CRM Deal", deal.name)
				doc.apply_fieldlevel_read_permissions()
				self.assertEqual(doc.bank_accounts[0].iban == iban, visible)

	def test_compliance_reads_every_client_and_sales_user_only_their_own(self):
		other = client("Individual", [make_person("Dummy Perm C4")], deal_owner=MGR).insert()
		own = client("Individual", [make_person("Dummy Perm C5")], deal_owner=SU).insert()

		frappe.set_user(CO)
		self.assertTrue(frappe.has_permission("CRM Deal", "read", other.name))
		self.assertIn(other.name, frappe.get_list("CRM Deal", pluck="name"))
		self.assertFalse(frappe.has_permission("CRM Deal", "delete", other.name))

		frappe.set_user(SU)
		names = frappe.get_list("CRM Deal", pluck="name")
		self.assertIn(own.name, names)
		self.assertNotIn(other.name, names)
		self.assertFalse(frappe.has_permission("CRM Deal", "read", other.name))
