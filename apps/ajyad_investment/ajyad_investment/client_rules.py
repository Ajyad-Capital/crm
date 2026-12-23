"""Client (CRM Deal) and Prospect (CRM Lead) rules: spec 4.1 client type, 4.3 client name.

Records with no client_type are standard CRM records and are left alone.
"""

import frappe
from frappe import _

PERSON_TYPES = ("Individual", "Joint")
COMPANY_TYPES = ("Corporate", "Trust", "Endowment")
CLIENT_TYPES = PERSON_TYPES + COMPANY_TYPES

DEAL = "CRM Deal"
LEAD = "CRM Lead"
ORGANIZATION = "CRM Organization"

# The organization link is `organization` on a Client and `client_organization` on a Prospect.
ORGANIZATION_FIELD = {DEAL: "organization", LEAD: "client_organization"}


# ---------------------------------------------------------------- rules (4.1)


def client_type_problems(doc, complete: bool) -> list[str]:
	"""Every problem with the record's contacts and organization, listed together.

	complete=False checks only what is never allowed. complete=True also checks the minimums,
	which a Client must always meet and a Prospect must meet to convert.
	"""
	client_type = doc.get("client_type")
	if not client_type:
		return []

	rows = [row for row in doc.get("contacts") or [] if row.contact]
	contacts = [row.contact for row in rows]
	organization = doc.get(ORGANIZATION_FIELD[doc.doctype])
	problems = []

	if len(contacts) != len(set(contacts)):
		problems.append(_("The same contact is listed more than once."))

	if client_type in PERSON_TYPES:
		if organization:
			problems.append(_("An {0} client cannot have an organization.").format(_(client_type)))
		if client_type == "Individual" and len(contacts) > 1:
			problems.append(_("An Individual client has exactly one contact."))
		if sum(1 for row in rows if row.is_primary) > 1:
			problems.append(_("Only one contact can be primary."))
		if complete:
			if client_type == "Individual" and not contacts:
				problems.append(_("An Individual client needs one contact."))
			if client_type == "Joint":
				if len(contacts) < 2:
					problems.append(_("A Joint client needs at least two contacts."))
				if sum(1 for row in rows if row.is_primary) != 1:
					problems.append(_("A Joint client needs exactly one primary contact."))
	else:
		if contacts:
			problems.append(
				_("A {0} client has no contacts of its own; its people are on the organization.").format(
					_(client_type)
				)
			)
		if complete:
			if not organization:
				problems.append(_("A {0} client needs an organization.").format(_(client_type)))
			elif not frappe.db.exists(
				"Organization Contact",
				{"parenttype": ORGANIZATION, "parent": organization, "parentfield": "linked_contacts"},
			):
				problems.append(_("The organization needs at least one linked contact."))

	return problems


def throw_problems(problems: list[str]):
	if problems:
		frappe.throw(
			"<br>".join(problems) if len(problems) > 1 else problems[0],
			title=_("Client details are not valid"),
		)


# Changing one of these can make a saved client lose its related-party minimum.
MINIMUM_FIELDS = ("client_type", "organization", "investing_on_own_behalf")


def validate_client(doc, method=None):
	if not doc.get("client_type"):
		return
	throw_problems(client_type_problems(doc, complete=True))
	set_client_name(doc)
	if not doc.is_new():
		validate_related_party_minimum(doc)


def validate_related_party_minimum(doc):
	"""Refuse a change that breaks the minimum. A client imported without related parties only warns."""
	from ajyad_investment.related_parties import client_minimum_problems

	problems = client_minimum_problems(doc)
	if not problems:
		return
	if not frappe.flags.in_ajyad_import and any(doc.has_value_changed(f) for f in MINIMUM_FIELDS):
		throw_problems(problems)
	for message in problems:
		frappe.msgprint(message, indicator="orange", alert=True)


# Fields a user edits on a Prospect; once it is converted they are read only.
PROSPECT_FIELDS = (
	"client_type",
	"client_organization",
	"client_services_officer",
	"converted_client",
	"salutation",
	"first_name",
	"middle_name",
	"last_name",
	"email",
	"mobile_no",
	"phone",
	"organization",
	"lead_owner",
	"source",
	"status",
)


def validate_prospect(doc, method=None):
	throw_problems(client_type_problems(doc, complete=False))
	validate_converted_prospect_is_read_only(doc)


def validate_converted_prospect_is_read_only(doc):
	before = doc.get_doc_before_save()
	if not before or not before.get("converted_client") or frappe.flags.ajyad_converting:
		return
	changed = [f for f in PROSPECT_FIELDS if doc.has_value_changed(f)]
	if [r.contact for r in doc.get("contacts") or []] != [r.contact for r in before.get("contacts") or []]:
		changed.append("contacts")
	if changed:
		frappe.throw(_("This prospect was converted to client {0} and is read only.").format(before.converted_client))


# ---------------------------------------------------------------- client name (4.3)


def legal_name(contact: str) -> str:
	"""The contact's full legal name, or its display name when the legal name is still blank."""
	full_legal_name, full_name = frappe.db.get_value("Contact", contact, ["full_legal_name", "full_name"])
	return (full_legal_name or full_name or "").strip()


def ordered_contacts(doc) -> list[str]:
	rows = [row for row in doc.get("contacts") or [] if row.contact]
	return [row.contact for row in sorted(rows, key=lambda row: not row.is_primary)]


def joint_name(contacts: list[str], names: dict[str, str] | None = None) -> str:
	names = names or {}
	return " & ".join(names.get(c) or legal_name(c) for c in contacts)


def computed_client_name(doc) -> str | None:
	"""The name the rules give, or None where the user may choose (a Joint client already named)."""
	if doc.client_type == "Individual":
		contacts = ordered_contacts(doc)
		return legal_name(contacts[0]) if contacts else ""
	if doc.client_type in COMPANY_TYPES:
		return frappe.db.get_value(ORGANIZATION, doc.organization, "organization_name") or ""
	if doc.client_type == "Joint" and not doc.client_name:
		return joint_name(ordered_contacts(doc))
	return None


def set_client_name(doc):
	name = computed_client_name(doc)
	if name is not None:
		doc.client_name = name


def update_names_for_contact(doc, method=None):
	"""Contact saved: a changed legal name flows into its clients' names."""
	before = doc.get_doc_before_save()
	if not before:
		return
	old = (before.full_legal_name or before.full_name or "").strip()
	new = (doc.full_legal_name or doc.full_name or "").strip()
	if old == new:
		return

	deals = frappe.get_all(
		"CRM Contacts",
		filters={"parenttype": DEAL, "parentfield": "contacts", "contact": doc.name},
		pluck="parent",
		distinct=True,
	)
	for deal in deals:
		client_type, client_name = frappe.db.get_value(DEAL, deal, ["client_type", "client_name"])
		if client_type == "Individual":
			frappe.db.set_value(DEAL, deal, "client_name", new)
		elif client_type == "Joint":
			# Only a name that is still the suggestion follows; a name the user typed is kept.
			contacts = ordered_contacts(frappe.get_doc(DEAL, deal))
			if client_name == joint_name(contacts, {doc.name: old}):
				frappe.db.set_value(DEAL, deal, "client_name", joint_name(contacts, {doc.name: new}))


def update_names_for_organization(doc, method=None, *args, **kwargs):
	"""Organization saved or renamed: its company clients take the new name."""
	for deal in frappe.get_all(
		DEAL, filters={"organization": doc.name, "client_type": ["in", COMPANY_TYPES]}, pluck="name"
	):
		frappe.db.set_value(DEAL, deal, "client_name", doc.organization_name)


def validate_organization_keeps_clients_complete(doc, method=None):
	"""A company client's organization must keep at least one linked contact (4.1)."""
	if doc.is_new() or any(row.contact for row in doc.get("linked_contacts") or []):
		return
	if frappe.db.exists(DEAL, {"organization": doc.name, "client_type": ["in", COMPANY_TYPES]}):
		frappe.throw(_("A company client uses this organization, so it needs at least one linked contact."))


# ---------------------------------------------------------------- prospect standard fields (3.2)


def fill_prospect_standard_fields(doc, method=None):
	"""Fill the standard lead name, email and phone, so standard CRM screens keep working."""
	if not doc.get("client_type") or doc.get("converted_client"):
		return

	contact = None
	if doc.client_type in COMPANY_TYPES:
		if doc.client_organization:
			doc.organization = frappe.db.get_value(ORGANIZATION, doc.client_organization, "organization_name")
			contact = first_linked_contact(doc.client_organization)
	else:
		contacts = ordered_contacts(doc)
		contact = contacts[0] if contacts else None

	if not contact:
		return
	c = frappe.db.get_value(
		"Contact",
		contact,
		["salutation", "first_name", "middle_name", "last_name", "email_id", "mobile_no", "phone"],
		as_dict=True,
	)
	doc.update(
		{
			"salutation": c.salutation,
			"first_name": c.first_name,
			"middle_name": c.middle_name,
			"last_name": c.last_name,
			"email": c.email_id,
			"mobile_no": c.mobile_no,
			"phone": c.phone,
		}
	)


def first_linked_contact(organization: str) -> str | None:
	rows = frappe.get_all(
		"Organization Contact",
		filters={"parenttype": ORGANIZATION, "parent": organization, "parentfield": "linked_contacts"},
		fields=["contact", "is_primary"],
		order_by="is_primary desc, idx asc",
		limit=1,
	)
	return rows[0].contact if rows else None
