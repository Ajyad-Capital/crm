"""The client's bank account (spec 4.6), one per client, kept on the client."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import bank_account, client, dummy_iban, make_person, make_user


def individual(suffix, **fields):
	return client("Individual", [make_person(f"Dummy Bank {suffix}")], **fields)


class TestBankAccount(IntegrationTestCase):
	def test_iban_is_cleaned_and_checked(self):
		iban = dummy_iban("00000000000101")
		spaced = " ".join(iban[i : i + 4] for i in range(0, len(iban), 4)).lower()
		doc = individual("K1", **bank_account(spaced)).insert()
		self.assertEqual(doc.iban, iban)

	def test_bad_iban_is_refused(self):
		good = dummy_iban("00000000000102")
		wrong_check = good[:2] + ("00" if good[2:4] != "00" else "01") + good[4:]
		for iban in (wrong_check, "BH12", "1234DUMY00000000000102"):
			with self.subTest(iban), self.assertRaises(frappe.ValidationError):
				individual("K2", **bank_account(iban)).insert()

	def test_the_account_is_optional(self):
		doc = individual("K3").insert()
		self.assertFalse(doc.iban)

	def test_once_entered_the_details_are_required(self):
		for i, field in enumerate(("bank_name", "account_holder_name", "iban", "swift_code")):
			with self.subTest(field), self.assertRaises(frappe.ValidationError):
				fields = {**bank_account(dummy_iban(f"0000000000012{i}")), field: None}
				individual(f"K4-{i}", **fields).insert()
		# A blank country or currency is filled from the site's defaults when it has them,
		# otherwise refused: never saved empty.
		for i, field in enumerate(("bank_country", "account_currency")):
			with self.subTest(field):
				try:
					doc = individual(f"K4-d{i}", **bank_account(dummy_iban(f"0000000000015{i}"), **{field: None})).insert()
				except frappe.ValidationError:
					continue
				self.assertTrue(doc.get(field))

	def test_yes_no_flags_and_optional_verification(self):
		doc = individual("K5", **bank_account(dummy_iban("00000000000105"))).insert()
		self.assertEqual((doc.primary_account, doc.bank_verified), ("No", "No"))
		doc = individual(
			"K6",
			**bank_account(
				dummy_iban("00000000000106"),
				primary_account="Yes",
				bank_verified="Yes",
				verification_method="Dummy call-back",
				verification_date="2026-01-01",
				verified_by="Administrator",
			),
		).insert()
		self.assertEqual((doc.primary_account, doc.bank_verified, doc.verification_method), ("Yes", "Yes", "Dummy call-back"))
		individual("K7", **bank_account(dummy_iban("00000000000107"), bank_verified="Yes")).insert()

	def test_swift_is_cleaned_and_checked(self):
		doc = individual("K8", **bank_account(dummy_iban("00000000000108"), swift_code=" dmcl bh bm ")).insert()
		self.assertEqual(doc.swift_code, "DMCLBHBM")
		for i, swift in enumerate(("DUMMBH", "DUMMBHB1X", "1UMMBHBM", "DUMM12BM", "DUMMBHBM-XX")):
			with self.subTest(swift), self.assertRaises(frappe.ValidationError):
				individual(f"K9-{i}", **bank_account(dummy_iban(f"0000000000014{i}"), swift_code=swift)).insert()

	def test_iban_on_another_client_needs_compliance(self):
		iban = dummy_iban("00000000000109")
		individual("K10", **bank_account(iban)).insert()
		with self.assertRaises(frappe.ValidationError):
			individual("K11", **bank_account(iban)).insert()

		sales = make_user("dummy.sales@example.com", ["Sales User"])
		compliance = make_user("dummy.compliance@example.com", ["Sales User", "Compliance"])
		try:
			frappe.set_user(sales)
			with self.assertRaises(frappe.ValidationError):
				individual("K12", **bank_account(iban, allow_shared_iban=1)).insert(ignore_permissions=True)

			frappe.set_user(compliance)
			doc = individual("K13", **bank_account(iban, allow_shared_iban=1)).insert(ignore_permissions=True)
			self.assertEqual(doc.shared_iban_allowed_by, compliance)
		finally:
			frappe.set_user("Administrator")

	def test_saving_again_keeps_its_own_iban(self):
		doc = individual("K14", **bank_account(dummy_iban("00000000000114"))).insert()
		doc.client_remarks = "Dummy edit"
		doc.save()

	def test_iban_country_different_from_bank_country_only_warns(self):
		doc = individual("K15", **bank_account(dummy_iban("00000000000115", country="AE"))).insert()
		self.assertTrue(doc.iban.startswith("AE"))

	def test_ordinary_deals_are_not_checked(self):
		doc = frappe.get_doc({"doctype": "CRM Deal", "iban": "not an iban"})
		doc.insert()
