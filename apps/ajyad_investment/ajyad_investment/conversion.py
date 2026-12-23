"""Convert to Client (spec 4.2).

Runs inside a savepoint, so a failure at any step leaves nothing behind: no client, no related
party, no CIF used, and the prospect unchanged. It reuses CRM's own conversion, so emails, calls
and notes carry over, and always hands it the prospect's existing contact and organization, so it
creates no duplicates.
"""

import frappe
from frappe import _

from ajyad_investment.cif import issue_cif
from ajyad_investment.client_rules import (
	COMPANY_TYPES,
	PERSON_TYPES,
	client_type_problems,
	first_linked_contact,
	throw_problems,
)
from ajyad_investment.related_parties import client_minimum_problems, form_rows_problems, role_names

SAVEPOINT = "ajyad_convert_to_client"
LEAD = "CRM Lead"
DEAL = "CRM Deal"


@frappe.whitelist()
def convert_to_client(prospect: str, related_parties: list | str | None = None) -> str:
	"""Convert a Prospect to a Client. `related_parties`: [{contact, roles, ownership_percent, signing_authority}]."""
	related_parties = frappe.parse_json(related_parties) if related_parties else []
	if not frappe.has_permission(LEAD, "write", prospect) or not frappe.has_permission(DEAL, "create"):
		frappe.throw(_("Not allowed to convert this prospect."), frappe.PermissionError)

	frappe.db.savepoint(SAVEPOINT)
	try:
		return _convert(prospect, related_parties)
	except Exception:
		try:
			frappe.db.rollback(save_point=SAVEPOINT)
		except Exception:
			# The database already undid the whole transaction (e.g. a deadlock) and the
			# savepoint with it. Roll back fully and report the original error.
			frappe.db.rollback()
		raise
	finally:
		frappe.flags.ajyad_converting = False
		frappe.flags.ajyad_issuing_cif = False


def _convert(prospect: str, related_parties: list[dict]) -> str:
	from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal, existing_deal, lock_lead

	lead = lock_lead(prospect)
	if not lead.client_type:
		frappe.throw(_("Choose a client type before converting the prospect."))
	if lead.converted_client or existing_deal(lead.name):
		frappe.throw(_("This prospect is already converted."))

	problems = client_type_problems(lead, complete=True)
	if lead.client_type in PERSON_TYPES and (lead.organization or "").strip():
		problems.append(
			_("Clear the Organization text on an {0} prospect; an employer belongs on the contact.").format(
				_(lead.client_type)
			)
		)
	problems += form_rows_problems(related_parties, lead.client_type)
	throw_problems(problems)

	deal_values = {"client_type": lead.client_type, "cif": issue_cif()}
	if lead.client_type in PERSON_TYPES:
		rows = [row for row in lead.contacts if row.contact]
		primary = next((row.contact for row in rows if row.is_primary), rows[0].contact)
		deal_values["contacts"] = [
			{"contact": row.contact, "is_primary": int(row.contact == primary)} for row in rows
		]
		deal_values["organization"] = None
		existing_contact, existing_organization = primary, None
	else:
		existing_organization = lead.client_organization
		existing_contact = first_linked_contact(existing_organization)
		deal_values["contacts"] = []
		deal_values["organization"] = existing_organization

	frappe.flags.ajyad_converting = True
	frappe.flags.ajyad_issuing_cif = True
	client = convert_to_deal(
		lead=lead.name,
		deal=deal_values,
		existing_contact=existing_contact,
		existing_organization=existing_organization,
		if_converted="Fail",
	)
	frappe.flags.ajyad_issuing_cif = False

	for row in related_parties:
		frappe.get_doc(
			{
				"doctype": "Related Party",
				"client": client,
				"contact": row.get("contact"),
				"roles": [{"role": role} for role in role_names(row.get("roles"))],
				"ownership_percent": row.get("ownership_percent"),
				"signing_authority": row.get("signing_authority"),
			}
		).insert()

	throw_problems(client_minimum_problems(frappe.get_doc(DEAL, client)))
	frappe.db.set_value(LEAD, lead.name, "converted_client", client)
	return client


def block_standard_conversion(doc, method=None):
	"""CRM's own Convert to Deal must not turn a typed Prospect into a Client."""
	if frappe.flags.ajyad_converting or not doc.get("lead"):
		return
	if frappe.db.get_value(LEAD, doc.lead, "client_type"):
		frappe.throw(_("Use Convert to Client for a prospect with a client type."))


@frappe.whitelist()
def conversion_contacts(prospect: str) -> list[dict]:
	"""For the conversion form: the people a company prospect's related parties can be chosen from."""
	lead = frappe.get_doc(LEAD, prospect)
	lead.check_permission("read")
	if lead.client_type not in COMPANY_TYPES or not lead.client_organization:
		return []
	return frappe.get_all(
		"Organization Contact",
		filters={"parenttype": "CRM Organization", "parent": lead.client_organization},
		fields=["contact", "contact_name", "position", "is_primary"],
		order_by="is_primary desc, idx asc",
	)
