import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import client, dummy_iban, make_bank, make_person, make_user


def account(iban, **kw):
	return {"bank": make_bank(), "iban": iban, "currency": "USD", **kw}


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
		rows = [account(dummy_iban("00000000000104"), is_primary=1), account(dummy_iban("00000000000105"), is_primary=1)]
		with self.assertRaises(frappe.ValidationError):
			individual("K4", rows).insert()

	def test_verified_needs_method_and_date_but_import_only_warns(self):
		with self.assertRaises(frappe.ValidationError):
			individual("K5", [account(dummy_iban("00000000000106"), is_verified=1)]).insert()
		individual(
			"K6",
			[account(dummy_iban("00000000000107"), is_verified=1, verification_method="Call-back", verification_date="2026-01-01")],
		).insert()
		frappe.flags.in_ajyad_import = True
		try:
			individual("K7", [account(dummy_iban("00000000000108"), is_verified=1)]).insert()
		finally:
			frappe.flags.in_ajyad_import = False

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
