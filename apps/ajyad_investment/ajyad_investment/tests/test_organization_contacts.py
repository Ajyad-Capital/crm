import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import make_contact, make_organization


def company_name(contact):
	return frappe.db.get_value("Contact", contact, "company_name")


def linked(org):
	return [row.contact for row in frappe.get_doc("CRM Organization", org).linked_contacts]


class TestOrganizationContacts(IntegrationTestCase):
	def test_same_contact_twice_is_refused(self):
		contact = make_contact("Dummy Person B1").name
		with self.assertRaises(frappe.ValidationError):
			make_organization("Dummy Org B1", contacts=[contact, contact])

	def test_only_one_primary(self):
		a, b = make_contact("Dummy Person B2").name, make_contact("Dummy Person B3").name
		org = frappe.get_doc({"doctype": "CRM Organization", "organization_name": "Dummy Org B2"})
		org.append("linked_contacts", {"contact": a, "is_primary": 1})
		org.append("linked_contacts", {"contact": b, "is_primary": 1})
		with self.assertRaises(frappe.ValidationError):
			org.insert()

	def test_linking_sets_company_name_and_unlinking_clears_it(self):
		contact = make_contact("Dummy Person B4").name
		org = make_organization("Dummy Org B4", contacts=[contact])
		self.assertEqual(company_name(contact), org.name)

		org.reload()
		org.set("linked_contacts", [])
		org.save()
		self.assertFalse(company_name(contact))

	def test_unlinking_moves_company_name_to_another_organization(self):
		contact = make_contact("Dummy Person B5").name
		first = make_organization("Dummy Org B5", contacts=[contact])
		second = make_organization("Dummy Org B6", contacts=[contact])
		self.assertEqual(company_name(contact), first.name)  # a second link keeps the first

		first.reload()
		first.set("linked_contacts", [])
		first.save()
		self.assertEqual(company_name(contact), second.name)

	def test_standard_screen_setting_company_name_links_the_contact(self):
		org = make_organization("Dummy Org B7")
		contact = make_contact("Dummy Person B7")
		contact.company_name = org.name
		contact.save()
		self.assertEqual(linked(org.name), [contact.name])

		contact.company_name = ""
		contact.save()
		self.assertEqual(linked(org.name), [])

	def test_company_name_text_that_is_not_an_organization_is_left_alone(self):
		contact = make_contact("Dummy Person B8", company_name="Dummy Text Only Co")
		self.assertEqual(company_name(contact.name), "Dummy Text Only Co")

	def test_renaming_the_organization_updates_company_name(self):
		contact = make_contact("Dummy Person B9").name
		make_organization("Dummy Org B9", contacts=[contact])
		frappe.rename_doc("CRM Organization", "Dummy Org B9", "Dummy Org B9 Renamed")
		self.assertEqual(company_name(contact), "Dummy Org B9 Renamed")
