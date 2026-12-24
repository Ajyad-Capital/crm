"""Related parties (owner's definition): the contacts who sign on behalf of a client."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.tests.utils import add_related_party, client, company_client, make_organization, make_person


class TestRelatedParty(IntegrationTestCase):
	def test_needs_sole_or_joint_signing_authority(self):
		doc, _person = company_client("R1")
		for authority in (None, "", "N/A", "Director"):
			with self.subTest(authority), self.assertRaises(frappe.ValidationError):
				add_related_party(doc.name, make_person(f"Dummy R1 {authority}"), authority)
		add_related_party(doc.name, make_person("Dummy R1 Joint"), "Joint")

	def test_needs_a_contact(self):
		doc, _person = company_client("R2")
		doc.append("related_parties", {"signing_authority": "Sole"})
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_a_contact_appears_once_per_client(self):
		doc, person = company_client("R3")
		with self.assertRaises(frappe.ValidationError):
			add_related_party(doc.name, person, "Joint")

	def test_the_same_person_may_sign_for_two_clients(self):
		first, person = company_client("R4a")
		second, _ = company_client("R4b")
		add_related_party(second.name, person)

	def test_company_client_keeps_at_least_one_related_party(self):
		for i, client_type in enumerate(("Corporate", "Trust", "Endowment")):
			with self.subTest(client_type):
				doc, _person = company_client(f"R5-{i}", client_type)
				doc.set("related_parties", [])
				with self.assertRaises(frappe.ValidationError):
					doc.save()
				doc.reload()
				doc.set("related_parties", [{"contact": make_person(f"Dummy R5-{i} B"), "signing_authority": "Joint"}])
				doc.save()  # replaced, not emptied

	def test_a_company_client_saved_without_any_only_warns(self):
		person = make_person("Dummy R6")
		org = make_organization("Dummy Company R6", contacts=[person]).name
		doc = client("Corporate", organization=org).insert()  # as the import may leave it
		doc.client_remarks = "Dummy edit"
		doc.save()

	def test_changing_organization_while_it_has_none_is_refused(self):
		person = make_person("Dummy R7")
		doc = client("Corporate", organization=make_organization("Dummy Company R7", contacts=[person]).name).insert()
		doc.organization = make_organization("Dummy Company R7 New", contacts=[person]).name
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_person_clients_need_none_and_may_have_some(self):
		a = make_person("Dummy R8")
		doc = client("Individual", [a]).insert()
		doc.investing_on_own_behalf = "No"
		doc.save()  # no UBO rule any more
		add_related_party(doc.name, make_person("Dummy R8 Signatory"))


class TestRelatedPartiesTab(IntegrationTestCase):
	"""The Related Parties tab's add, change and remove calls."""

	def test_add_creates_a_new_contact_and_lists_it(self):
		from ajyad_investment.related_parties import add_related_party as add, get_related_parties

		doc, _person = company_client("T1")
		contact = add(doc.name, "Joint", first_name="Dummy", last_name="Tab Signatory T1",
			email="dummy.t1@example.com", mobile="+97300000001")
		rows = {r["contact"]: r for r in get_related_parties(doc.name)}
		self.assertEqual(rows[contact]["signing_authority"], "Joint")
		self.assertEqual(rows[contact]["email_id"], "dummy.t1@example.com")
		self.assertEqual(rows[contact]["mobile_no"], "+97300000001")

	def test_add_an_existing_contact(self):
		from ajyad_investment.related_parties import add_related_party as add

		doc, _person = company_client("T2")
		other = make_person("Dummy Existing T2")
		add(doc.name, "Sole", contact=other)
		self.assertIn(other, [r.contact for r in frappe.get_doc("CRM Deal", doc.name).related_parties])

	def test_a_refused_add_leaves_no_new_contact(self):
		from ajyad_investment.related_parties import add_related_party as add

		doc, person = company_client("T3")
		before = frappe.db.count("Contact")
		for kwargs in ({"signing_authority": "N/A", "first_name": "Dummy T3"},
			{"signing_authority": "Sole"},  # no name, no contact
			{"signing_authority": "Sole", "contact": person}):  # already listed
			with self.subTest(kwargs), self.assertRaises(frappe.ValidationError):
				add(doc.name, **kwargs)
		self.assertEqual(frappe.db.count("Contact"), before)

	def test_a_client_that_fails_to_save_rolls_back_the_new_contact(self):
		from unittest.mock import patch

		from ajyad_investment.related_parties import add_related_party as add

		doc, _person = company_client("T3b")
		before = frappe.db.count("Contact")
		with patch("frappe.model.document.Document.save", side_effect=frappe.ValidationError("Dummy")):
			with self.assertRaises(frappe.ValidationError):
				add(doc.name, "Sole", first_name="Dummy T3b")
		self.assertEqual(frappe.db.count("Contact"), before)

	def test_change_and_remove_go_through_the_rules(self):
		from ajyad_investment.related_parties import (
			add_related_party as add, remove_related_party, set_signing_authority,
		)

		doc, person = company_client("T4")
		set_signing_authority(doc.name, person, "Joint")
		self.assertEqual(frappe.get_doc("CRM Deal", doc.name).related_parties[0].signing_authority, "Joint")
		with self.assertRaises(frappe.ValidationError):
			set_signing_authority(doc.name, person, "N/A")
		with self.assertRaises(frappe.ValidationError):
			remove_related_party(doc.name, person)  # the last one of a company client
		other = add(doc.name, "Sole", first_name="Dummy", last_name="T4 Second")
		remove_related_party(doc.name, person)
		self.assertEqual([r.contact for r in frappe.get_doc("CRM Deal", doc.name).related_parties], [other])

	def test_needs_write_access_to_the_client(self):
		from ajyad_investment.related_parties import add_related_party as add

		doc, _person = company_client("T5")
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				add(doc.name, "Sole", first_name="Dummy T5")
		finally:
			frappe.set_user("Administrator")
