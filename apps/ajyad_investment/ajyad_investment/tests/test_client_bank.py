import frappe
from frappe.tests import IntegrationTestCase


def make_bank(swift, name="Dummy Bank", country="Bahrain"):
	return frappe.get_doc(
		{"doctype": "Client Bank", "swift_code": swift, "bank_name": name, "country": country}
	).insert()


class TestClientBank(IntegrationTestCase):
	def test_swift_is_cleaned_and_names_the_bank(self):
		# A code no other test or dummy record uses.
		bank = make_bank(" dmcl bh bm ")
		self.assertEqual(bank.swift_code, "DMCLBHBM")
		self.assertEqual(bank.name, "DMCLBHBM")

	def test_eight_and_eleven_characters_are_accepted(self):
		make_bank("DUMMBHB1")
		make_bank("DUMMBHB1XXX")

	def test_invalid_swift_is_refused(self):
		for swift in ("DUMMBH", "DUMMBHB1X", "1UMMBHBM", "DUMM12BM", "DUMMBHBM-XX"):
			with self.assertRaises(frappe.ValidationError, msg=swift):
				make_bank(swift)

	def test_swift_is_unique(self):
		make_bank("DUPEBHBM")
		with self.assertRaises(frappe.DuplicateEntryError):
			make_bank("dupebhbm")
