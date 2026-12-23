import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import client, make_organization, make_person

COMPANY_TYPES = ("Corporate", "Trust", "Endowment")


def message_of(context):
	return str(context.exception)


class TestIndividualClient(IntegrationTestCase):
	def test_one_contact_is_valid_and_named_from_the_legal_name(self):
		a = make_person("Dummy A1", "Dummy Person A1 Legal")
		doc = client("Individual", [a]).insert()
		self.assertEqual(doc.client_name, "Dummy Person A1 Legal")

	def test_no_contact_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			client("Individual").insert()

	def test_second_contact_is_refused(self):
		a, b = make_person("Dummy A2"), make_person("Dummy A3")
		with self.assertRaises(frappe.ValidationError):
			client("Individual", [a, b], primary=a).insert()

	def test_organization_is_refused(self):
		a = make_person("Dummy A4")
		org = make_organization("Dummy Org A4", contacts=[a]).name
		with self.assertRaises(frappe.ValidationError):
			client("Individual", [a], organization=org).insert()

	def test_name_is_read_only(self):
		a = make_person("Dummy A5", "Dummy Person A5 Legal")
		doc = client("Individual", [a], client_name="Typed Name").insert()
		self.assertEqual(doc.client_name, "Dummy Person A5 Legal")

	def test_legal_name_change_updates_the_client_name(self):
		a = make_person("Dummy A6", "Dummy Person A6 Legal")
		doc = client("Individual", [a]).insert()
		contact = frappe.get_doc("Contact", a)
		contact.full_legal_name = "Dummy Person A6 New Legal"
		contact.save()
		self.assertEqual(frappe.db.get_value("CRM Deal", doc.name, "client_name"), "Dummy Person A6 New Legal")

	def test_all_problems_are_listed_together(self):
		a, b = make_person("Dummy A7"), make_person("Dummy A8")
		org = make_organization("Dummy Org A7", contacts=[a]).name
		with self.assertRaises(frappe.ValidationError) as ctx:
			client("Individual", [a, b], organization=org, primary=a).insert()
		self.assertIn("cannot have an organization", message_of(ctx))
		self.assertIn("exactly one contact", message_of(ctx))


class TestJointClient(IntegrationTestCase):
	def test_two_contacts_with_one_primary_are_valid_and_get_a_suggested_name(self):
		a, b = make_person("Dummy J1", "Dummy Legal J1"), make_person("Dummy J2", "Dummy Legal J2")
		doc = client("Joint", [b, a], primary=a).insert()
		self.assertEqual(doc.client_name, "Dummy Legal J1 & Dummy Legal J2")  # primary first

	def test_one_contact_is_refused(self):
		a = make_person("Dummy J3")
		with self.assertRaises(frappe.ValidationError):
			client("Joint", [a]).insert()

	def test_no_primary_is_refused(self):
		a, b = make_person("Dummy J4"), make_person("Dummy J5")
		with self.assertRaises(frappe.ValidationError):
			client("Joint", [a, b]).insert()

	def test_two_primaries_are_refused(self):
		a, b = make_person("Dummy J6"), make_person("Dummy J7")
		doc = client("Joint", [a, b])
		for row in doc.contacts:
			row.is_primary = 1
		with self.assertRaises(frappe.ValidationError):
			doc.insert()

	def test_same_contact_twice_is_refused(self):
		a, b = make_person("Dummy J8"), make_person("Dummy J9")
		with self.assertRaises(frappe.ValidationError):
			client("Joint", [a, b, a], primary=b).insert()

	def test_organization_is_refused(self):
		a, b = make_person("Dummy J10"), make_person("Dummy J11")
		org = make_organization("Dummy Org J10", contacts=[a]).name
		with self.assertRaises(frappe.ValidationError):
			client("Joint", [a, b], organization=org, primary=a).insert()

	def test_name_is_editable(self):
		a, b = make_person("Dummy J12"), make_person("Dummy J13")
		doc = client("Joint", [a, b], primary=a, client_name="Dummy Family Account").insert()
		self.assertEqual(doc.client_name, "Dummy Family Account")

	def test_legal_name_change_updates_only_a_suggested_name(self):
		a, b = make_person("Dummy J14", "Dummy Legal J14"), make_person("Dummy J15", "Dummy Legal J15")
		suggested = client("Joint", [a, b], primary=a).insert()
		typed = client("Joint", [a, b], primary=a, client_name="Dummy Typed Joint").insert()

		contact = frappe.get_doc("Contact", b)
		contact.full_legal_name = "Dummy Legal J15 New"
		contact.save()

		self.assertEqual(
			frappe.db.get_value("CRM Deal", suggested.name, "client_name"),
			"Dummy Legal J14 & Dummy Legal J15 New",
		)
		self.assertEqual(frappe.db.get_value("CRM Deal", typed.name, "client_name"), "Dummy Typed Joint")


class TestCompanyClients(IntegrationTestCase):
	"""Corporate, Trust and Endowment follow the same rules."""

	def test_organization_with_a_linked_contact_is_valid_and_names_the_client(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				person = make_person(f"Dummy C1-{i}")
				org = make_organization(f"Dummy Org C1-{i}", contacts=[person]).name
				doc = client(client_type, organization=org, client_name="Typed").insert()
				self.assertEqual(doc.client_name, org)

	def test_no_organization_is_refused(self):
		for client_type in COMPANY_TYPES:
			with self.subTest(client_type), self.assertRaises(frappe.ValidationError):
				client(client_type).insert()

	def test_organization_without_linked_contacts_is_refused(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			org = make_organization(f"Dummy Org C2-{i}").name
			with self.subTest(client_type), self.assertRaises(frappe.ValidationError):
				client(client_type, organization=org).insert()

	def test_contacts_on_the_client_are_refused(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			person = make_person(f"Dummy C3-{i}")
			org = make_organization(f"Dummy Org C3-{i}", contacts=[person]).name
			with self.subTest(client_type), self.assertRaises(frappe.ValidationError):
				client(client_type, [person], organization=org).insert()

	def test_unlinking_the_last_contact_of_a_client_organization_is_refused(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				person = make_person(f"Dummy C4-{i}")
				org = make_organization(f"Dummy Org C4-{i}", contacts=[person])
				client(client_type, organization=org.name).insert()
				org.reload()
				org.set("linked_contacts", [])
				with self.assertRaises(frappe.ValidationError):
					org.save()

	def test_renaming_the_organization_updates_the_client_name(self):
		for i, client_type in enumerate(COMPANY_TYPES):
			with self.subTest(client_type):
				person = make_person(f"Dummy C5-{i}")
				org = make_organization(f"Dummy Org C5-{i}", contacts=[person]).name
				doc = client(client_type, organization=org).insert()
				frappe.rename_doc("CRM Organization", org, f"Dummy Org C5-{i} Renamed")
				self.assertEqual(
					frappe.db.get_value("CRM Deal", doc.name, "client_name"), f"Dummy Org C5-{i} Renamed"
				)


class TestStandardDeals(IntegrationTestCase):
	def test_deal_without_client_type_is_left_alone(self):
		doc = frappe.get_doc({"doctype": "CRM Deal"}).insert()
		self.assertFalse(doc.client_name)

	def test_blank_cif_and_investor_account_number_do_not_clash(self):
		frappe.get_doc({"doctype": "CRM Deal"}).insert()
		frappe.get_doc({"doctype": "CRM Deal"}).insert()
