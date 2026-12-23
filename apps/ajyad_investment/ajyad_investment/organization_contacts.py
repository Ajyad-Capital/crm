"""Keep CRM Organization.linked_contacts and Contact.company_name in step.

linked_contacts is the source. The standard CRM screens only know Contact.company_name: the
Organization page lists contacts by it and adds a contact by setting it. A contact holds one
company_name, so when a person is on several organizations it names one of them.
"""

import frappe
from frappe import _

ORGANIZATION = "CRM Organization"


def validate_organization(doc, method=None):
	seen = set()
	for row in doc.get("linked_contacts") or []:
		if row.contact in seen:
			frappe.throw(_("Row {0}: this contact is already linked to the organization.").format(row.idx))
		seen.add(row.contact)

	if sum(1 for row in doc.get("linked_contacts") or [] if row.is_primary) > 1:
		frappe.throw(_("Only one linked contact can be primary."))


def sync_company_name_from_organization(doc, method=None):
	"""Organization saved: point added contacts at it, and move removed ones elsewhere."""
	current = linked_contact_names(doc)
	before = doc.get_doc_before_save()
	previous = linked_contact_names(before) if before else set()

	for contact in current - previous:
		company = frappe.db.get_value("Contact", contact, "company_name")
		if company and company != doc.name and company in organizations_listing(contact):
			continue  # already names another organization that lists this person
		if company != doc.name:
			frappe.db.set_value("Contact", contact, "company_name", doc.name)

	for contact in previous - current:
		if frappe.db.get_value("Contact", contact, "company_name") != doc.name:
			continue
		others = sorted(organizations_listing(contact) - {doc.name})
		frappe.db.set_value("Contact", contact, "company_name", others[0] if others else "")


def sync_organization_from_contact(doc, method=None):
	"""Contact saved with a new company_name, e.g. from the standard Organization page."""
	before = doc.get_doc_before_save()
	old = before.company_name if before else None
	new = doc.company_name
	if old == new:
		return

	if new and frappe.db.exists(ORGANIZATION, new) and new not in organizations_listing(doc.name):
		org = frappe.get_doc(ORGANIZATION, new)
		org.append("linked_contacts", {"contact": doc.name})
		org.save(ignore_permissions=True)

	if old and frappe.db.exists(ORGANIZATION, old) and old in organizations_listing(doc.name):
		org = frappe.get_doc(ORGANIZATION, old)
		org.set("linked_contacts", [row for row in org.linked_contacts if row.contact != doc.name])
		org.save(ignore_permissions=True)


def rename_company_name(doc, method=None, old=None, new=None, merge=False):
	frappe.db.set_value("Contact", {"company_name": old}, "company_name", new)


def linked_contact_names(doc) -> set[str]:
	return {row.contact for row in doc.get("linked_contacts") or [] if row.contact}


def organizations_listing(contact: str) -> set[str]:
	return set(
		frappe.get_all(
			"Organization Contact",
			filters={"contact": contact, "parenttype": ORGANIZATION, "parentfield": "linked_contacts"},
			pluck="parent",
		)
	)
