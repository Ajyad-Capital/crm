import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import bank_account, client, dummy_iban, make_person, make_user


def account(iban, **kw):
	return bank_account(iban, **kw)


def individual(suffix, accounts):
	doc = client("Individual", [make_person(f"Dummy Bank {suffix}")])
	for row in accounts:
		doc.append("bank_accounts", row)
	return doc


class TestBankAccounts(IntegrationTestCase):
	def test_iban_is_cleaned_and_checked(self):
		iban = dummy_iban("00000000000101")
		spaced = " ".join(iban[i : i + 4] for i in range(0, len(iban), 4)).lower()
		doc = individual("K1", [account(spaced)]).insert()
		self.assertEqual(doc.bank_accounts[0].iban, iban)

	def test_bad_iban_is_refused(self):
		good = dummy_iban("00000000000102")
		wrong_check = good[:2] + ("00" if good[2:4] != "00" else "01") + good[4:]
		for iban in (wrong_check, "BH12", "1234DUMY00000000000102"):
			with self.subTest(iban), self.assertRaises(frappe.ValidationError):
				individual("K2", [account(iban)]).insert()

	def test_same_iban_twice_on_a_client_is_refused(self):
		iban = dummy_iban("00000000000103")
		with self.assertRaises(frappe.ValidationError):
			individual("K3", [account(iban), account(iban)]).insert()

	def test_at_most_one_primary(self):
		rows = [account(dummy_iban("00000000000104"), is_primary="Yes"), account(dummy_iban("00000000000105"), is_primary="Yes")]
		with self.assertRaises(frappe.ValidationError):
			individual("K4", rows).insert()

	def test_one_primary_and_others_not(self):
		rows = [account(dummy_iban("00000000000111"), is_primary="Yes"), account(dummy_iban("00000000000112"))]
		doc = individual("K4b", rows).insert()
		self.assertEqual([r.is_primary for r in doc.bank_accounts], ["Yes", "No"])

	def test_required_fields(self):
		for i, field in enumerate(("bank_name", "account_holder_name", "swift_code")):
			with self.subTest(field), self.assertRaises(frappe.ValidationError):
				individual(f"K5-{i}", [account(dummy_iban(f"0000000000013{i}"), **{field: None})]).insert()
		# A blank country or currency is filled from the site's defaults when it has them, otherwise
		# refused: never saved empty.
		for i, field in enumerate(("country", "currency")):
			with self.subTest(field):
				try:
					doc = individual(f"K5-d{i}", [account(dummy_iban(f"0000000000015{i}"), **{field: None})]).insert()
				except frappe.MandatoryError:
					continue
				self.assertTrue(doc.bank_accounts[0].get(field))

	def test_verification_details_are_optional(self):
		doc = individual("K6", [account(dummy_iban("00000000000107"), is_verified="Yes")]).insert()
		self.assertEqual(doc.bank_accounts[0].is_verified, "Yes")
		doc = individual(
			"K7",
			[account(dummy_iban("00000000000108"), is_verified="Yes", verification_method="Dummy call-back",
				verification_date="2026-01-01", verified_by="Administrator")],
		).insert()
		self.assertEqual(doc.bank_accounts[0].verification_method, "Dummy call-back")

	def test_swift_is_cleaned_and_checked(self):
		doc = individual("K13", [account(dummy_iban("00000000000113"), swift_code=" dmcl bh bm ")]).insert()
		self.assertEqual(doc.bank_accounts[0].swift_code, "DMCLBHBM")
		for i, swift in enumerate(("DUMMBH", "DUMMBHB1X", "1UMMBHBM", "DUMM12BM", "DUMMBHBM-XX")):
			with self.subTest(swift), self.assertRaises(frappe.ValidationError):
				individual(f"K14-{i}", [account(dummy_iban(f"0000000000014{i}"), swift_code=swift)]).insert()

	def test_iban_on_another_client_needs_compliance(self):
		iban = dummy_iban("00000000000109")
		individual("K8", [account(iban)]).insert()
		with self.assertRaises(frappe.ValidationError):
			individual("K9", [account(iban)]).insert()

		sales = make_user("dummy.sales@example.com", ["Sales User"])
		compliance = make_user("dummy.compliance@example.com", ["Sales User", "Compliance"])
		try:
			frappe.set_user(sales)
			with self.assertRaises(frappe.ValidationError):
				individual("K10", [account(iban, allow_shared_iban=1)]).insert(ignore_permissions=True)

			frappe.set_user(compliance)
			doc = individual("K11", [account(iban, allow_shared_iban=1)]).insert(ignore_permissions=True)
			self.assertEqual(doc.bank_accounts[0].shared_iban_allowed_by, compliance)
		finally:
			frappe.set_user("Administrator")

	def test_iban_country_different_from_bank_country_only_warns(self):
		doc = individual("K12", [account(dummy_iban("00000000000110", country="AE"))]).insert()
		self.assertEqual(len(doc.bank_accounts), 1)
