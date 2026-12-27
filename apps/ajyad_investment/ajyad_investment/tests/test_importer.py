"""Phase 6 done-when: a dry run saves nothing; a real run loads all tabs; running twice creates no
duplicates; one bad row rolls back everything. Uses the dummy workbook built in code."""

import shutil
import tempfile

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.currency import get_system_currency
from ajyad_investment.importer import ImportFailed, run
from ajyad_investment.tests import dummy_workbook
from ajyad_investment.tests.dummy_workbook import CIFS, PRODUCT
from ajyad_investment.tests.utils import dummy_iban, other_currency

COUNTED = ["CRM Deal", "Contact", "CRM Organization", "Related Party", "Client Document", "Client Subscription", "Investment Transaction", "Address"]


def counts():
	return {d: frappe.db.count(d) for d in COUNTED}


class TestImporter(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# The importer rolls back the whole transaction, so the product it needs is committed here.
		cls.created_product = not frappe.db.exists("Investment Product", PRODUCT)
		if cls.created_product:
			frappe.get_doc(
				{"doctype": "Investment Product", "product_name": PRODUCT, "asset_class": "Real Estate", "annual_return_percent": 10, "day_count_basis": 360}
			).insert()
			frappe.db.commit()
		elif frappe.db.get_value("Investment Product", PRODUCT, "currency") != get_system_currency():
			# Left by an earlier run, before the site's currency changed.
			frappe.db.set_value("Investment Product", PRODUCT, "currency", get_system_currency())
			frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		if cls.created_product:  # never delete a product that was there before, with its subscriptions
			frappe.delete_doc("Investment Product", PRODUCT, force=True, ignore_missing=True)
			frappe.db.commit()
		super().tearDownClass()

	def setUp(self):
		self.folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.folder)
		self.assertFalse(frappe.db.exists("CRM Deal", {"cif": ["in", CIFS]}), "dummy CIFs already used on this site")

	def tearDown(self):
		frappe.db.rollback()  # nothing the import saved outlives the test

	def files(self, change=None):
		return dummy_workbook.build(self.folder, change)

	def deal(self, cif):
		return frappe.get_doc("CRM Deal", {"cif": cif})

	def test_dry_run_saves_nothing(self):
		before = counts()
		result = run(**self.files())
		self.assertEqual(result["errors"], [])
		self.assertFalse(result["saved"])
		self.assertGreater(result["counts"]["CRM Deal: created"], 0)
		self.assertEqual(counts(), before)

	def test_real_run_loads_all_tabs(self):
		result = run(**self.files(), dry_run=False)
		self.assertEqual(result["errors"], [], result["errors"])
		self.assertTrue(result["saved"])

		person = self.deal("80001")
		self.assertEqual((person.client_type, person.client_name, person.deal_owner, person.status), ("Individual", "Dummy Import Person A", "Administrator", "Active"))
		self.assertEqual((person.risk_rating, person.document_folder, person.investing_on_own_behalf), ("Low", "Dummy/Folder/A", "No"))
		self.assertEqual(person.client_country, "Bahrain")
		self.assertEqual(person.total_commitment, f"{get_system_currency()} 100,000.00")
		self.assertEqual(
			(person.bank_name, person.bank_country, person.account_holder_name, person.swift_code),
			("Dummy Bank", "Bahrain", "Dummy Import Person A", "DUMYBHBM"),
		)
		self.assertEqual((person.account_currency, person.primary_account, person.bank_verified), ("USD", "Yes", "No"))
		contact = frappe.get_doc("Contact", person.contacts[0].contact)
		self.assertEqual(contact.first_name, "Dummy Import Person A")  # no guessed split
		self.assertEqual([p.phone for p in contact.phone_nos], ["+97330000001", "+97330000002"])  # code not doubled
		self.assertEqual(len(contact.tax_residencies), 1)
		addresses = frappe.get_all("Dynamic Link", filters={"parenttype": "Address", "link_name": contact.name}, pluck="parent")
		self.assertEqual(sorted(frappe.db.get_value("Address", a, "address_type") for a in addresses), ["Personal", "Postal"])
		passport = frappe.get_doc("Client Document", {"document_number": "DP0000001"})
		self.assertEqual((passport.contact, passport.status), (contact.name, "Expired"))
		self.assertEqual(person.related_parties, [])  # column AQ (UBO) is not a related party

		joint = self.deal("80002")
		self.assertEqual((joint.client_type, len(joint.contacts), joint.status), ("Joint", 2, "Dormant"))
		self.assertEqual(frappe.db.count("Client Document", {"document_type": "Proof of Address", "contact": ["in", [c.contact for c in joint.contacts]]}), 2)

		company = self.deal("80003")
		self.assertEqual(company.organization, "Dummy Import Company D")
		# Only rows with Sole or Joint signing authority are related parties.
		parties = {frappe.db.get_value("Contact", r.contact, "full_legal_name"): r.signing_authority for r in company.related_parties}
		self.assertEqual(parties, {"Dummy Import Signatory F": "Sole"})
		org = frappe.get_doc("CRM Organization", company.organization)
		self.assertEqual(len(org.linked_contacts), 2)
		self.assertEqual(frappe.db.get_value("Client Document", {"document_number": "DCR-0001"}, "organization"), org.name)

		self.assertEqual(self.deal("80004").client_type, "Endowment")  # "Endownment " cleaned

		self.assertEqual(frappe.db.count("Investment Transaction", {"client": ["in", [person.name, company.name]], "docstatus": 1}), 2)
		subscriptions = frappe.get_all("Client Subscription", filters={"client": ["in", [person.name, company.name]]}, pluck="name")
		self.assertEqual(frappe.db.count("Client Document", {"document_type": "Subscription Agreement", "subscription": ["in", subscriptions]}), 1)
		self.assertGreater(frappe.db.get_single_value("Ajyad CRM Settings", "next_cif"), 80004)

		warnings = "\n".join(result["warnings"])
		self.assertIn("no person named", warnings)
		self.assertIn("phase 2 cells", warnings)
		self.assertIn("maturity date", warnings)
		self.assertIn("mailing address", warnings)
		self.assertIn("no Sole or Joint signing authority", warnings)
		self.assertIn("UBO names not imported", warnings)
		self.assertIn("needs at least one related party", warnings)  # the Endowment's only row has none

	def test_running_twice_creates_no_duplicates(self):
		files = self.files()
		run(**files, dry_run=False)
		after_first = counts()
		second = run(**files, dry_run=False)
		self.assertEqual(second["errors"], [], second["errors"])
		self.assertEqual(counts(), after_first)
		self.assertNotIn("CRM Deal: created", second["counts"])
		self.assertEqual(second["counts"]["Investment Transaction: matched"], 2)

	def test_one_bad_row_rolls_back_everything(self):
		def no_city(rows):
			rows["Individual Details"][1]["Z"] = None  # address line without a city

		before = counts()
		with self.assertRaises(ImportFailed):
			run(**self.files(no_city), dry_run=False)
		self.assertEqual(counts(), before)
		self.assertFalse(frappe.db.exists("CRM Deal", {"cif": ["in", CIFS]}))

	def test_errors_name_the_place_but_never_the_value(self):
		def bad(rows):
			rows["Individual Details"][1]["Z"] = None
			rows["Client Master"][1]["D"] = "Dummy Unknown Manager"
			rows["Bank Details"][0]["F"] = "BAD"
			rows["Individual Details"][0]["V"] = "Dummy Import not-an-email"

		result = run(**self.files(bad))
		errors = "\n".join(result["errors"])
		self.assertIn("tab 'Individual Details', row 8, column Z (City): an address needs a city and a country", errors)
		self.assertIn("tab 'Client Master', row 8, column D", errors)
		self.assertIn("tab 'Bank Details', row 7", errors)
		self.assertIn("column V (Email)", errors)
		for value in ("Dummy Unknown Manager", "BAD", "not-an-email", "Dummy Import", "DUMYBHBM", "Dummy Road"):
			self.assertNotIn(value, errors)

	def test_only_the_system_currency_is_accepted_for_amounts(self):
		def wrong_currency(rows):
			rows["Investments"][1]["F"] = other_currency()

		errors = "\n".join(run(**self.files(wrong_currency))["errors"])
		self.assertIn(f"tab 'Investments', row 8, column F (Currency): is not {get_system_currency()}, the system currency", errors)

	def test_the_bank_account_may_be_in_any_currency(self):
		def other_bank_currency(rows):
			rows["Bank Details"][0]["G"] = other_currency()

		self.assertEqual(run(**self.files(other_bank_currency))["errors"], [])

	def test_an_unknown_bank_currency_is_an_error(self):
		def unknown(rows):
			rows["Bank Details"][0]["G"] = "XQZ"

		errors = "\n".join(run(**self.files(unknown))["errors"])
		self.assertIn("tab 'Bank Details', row 7, column G (Currency): is not a known currency code", errors)

	def test_a_product_in_another_currency_is_an_error(self):
		frappe.db.set_value("Investment Product", PRODUCT, "currency", other_currency())
		try:
			errors = "\n".join(run(**self.files())["errors"])
		finally:
			frappe.db.set_value("Investment Product", PRODUCT, "currency", get_system_currency())
		self.assertIn(f"column B (Product): the product is not in {get_system_currency()}, the system currency", errors)

	def test_a_second_bank_account_for_a_client_is_an_error(self):
		def two_accounts(rows):
			second = dict(rows["Bank Details"][0])
			second["E"] = dummy_iban("00000000080009")
			rows["Bank Details"].append(second)

		result = run(**self.files(two_accounts))
		errors = "\n".join(result["errors"])
		self.assertIn("tab 'Bank Details', row 9, column A (Client): this client already has a bank account", errors)

	def test_a_changed_header_stops_before_reading_rows(self):
		files = self.files()
		from openpyxl import load_workbook

		workbook = load_workbook(files["path"])
		workbook["Bank Details"]["E4"] = "Account Number"
		workbook.save(files["path"])
		result = run(**files)
		self.assertEqual(result["errors"], ["tab 'Bank Details', row 4, column E (IBAN): header should be 'IBAN', found 'Account Number'"])
		self.assertEqual(result["counts"], {})

	def test_header_corrections_file(self):
		files = self.files()
		from openpyxl import load_workbook

		workbook = load_workbook(files["path"])
		workbook["Bank Details"]["E4"] = "IBAN No."
		workbook.save(files["path"])
		corrections = f"{self.folder}/headers.json"
		with open(corrections, "w") as f:
			f.write('{"Bank Details": {"E": "IBAN No."}}')
		self.assertEqual(run(**files, headers=corrections)["errors"], [])

	def test_blank_individual_reference_needs_one_exact_name_match(self):
		def unmatched(rows):
			rows["Individual Details"][0]["F"] = "Dummy Import Someone Else"

		errors = "\n".join(run(**self.files(unmatched))["errors"])
		self.assertIn("row 7, column A (Client Reference): client reference is blank and the full legal name matches no client", errors)
