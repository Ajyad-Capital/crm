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
