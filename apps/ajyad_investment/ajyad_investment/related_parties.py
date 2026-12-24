"""Related parties (owner's definition): the contacts who sign on behalf of a client, each with
Sole or Joint signing authority. They are rows of the client's Related Parties table.

Rules: every row names a contact and a signing authority; a contact appears once per client;
a Corporate, Trust or Endowment client needs at least one related party.
"""

import frappe
from frappe import _

COMPANY_TYPES = ("Corporate", "Trust", "Endowment")
PERSON_TYPES = ("Individual", "Joint")
SIGNING_AUTHORITIES = ("Sole", "Joint")


def _get(row, key):
	return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def rows_problems(rows) -> list[str]:
	"""Problems with a list of related parties, whether table rows or rows from the conversion form."""
	problems = []
	seen = set()
	for i, row in enumerate(rows or [], start=1):
		label = _("Related party {0}").format(i)
		contact = _get(row, "contact")
		if not contact:
			problems.append(_("{0}: choose a contact.").format(label))
		elif contact in seen:
			problems.append(_("{0}: this contact is already a related party of this client.").format(label))
		seen.add(contact)
		if _get(row, "signing_authority") not in SIGNING_AUTHORITIES:
			problems.append(_("{0}: choose Sole or Joint signing authority.").format(label))
	return problems


def minimum_problem(client_type, rows):
	if client_type in COMPANY_TYPES and not rows:
		return _("A {0} client needs at least one related party who signs on its behalf.").format(_(client_type))
	return None


def form_rows_problems(rows: list[dict], client_type: str) -> list[str]:
	"""For the conversion form: the rows' problems and the company minimum, listed together."""
	problems = rows_problems(rows)
	missing = minimum_problem(client_type, rows)
	return problems + ([missing] if missing else [])


def client_minimum_problems(client) -> list[str]:
	missing = minimum_problem(client.client_type, client.get("related_parties"))
	return [missing] if missing else []


def validate_related_parties(doc, method=None):
	"""CRM Deal validate. Conversion makes sure a new company client has a related party. On a saved
	client, removing the last one, or changing its type or organization while it has none, is
	refused; a client that never had one (an import) only warns."""
	from ajyad_investment.client_rules import throw_problems

	if not doc.get("client_type"):
		return
	throw_problems(rows_problems(doc.get("related_parties")))
	missing = minimum_problem(doc.client_type, doc.get("related_parties"))
	if not missing or doc.is_new():
		return
	before = doc.get_doc_before_save()
	lost = before is not None and bool(before.get("related_parties"))
	changed = before is not None and (
		before.client_type != doc.client_type or before.organization != doc.organization
	)
	if (lost or changed) and not frappe.flags.in_ajyad_import:
		throw_problems([missing])
	frappe.msgprint(missing, indicator="orange", alert=True)


# ---- Related Parties tab on the Client page --------------------------------------------------
# Each change is saved through the client, so the rules above run every time.


def _client(client: str, ptype: str):
	deal = frappe.get_doc("CRM Deal", client)
	deal.check_permission(ptype)
	if not deal.get("client_type"):
		frappe.throw(_("Only investment clients have related parties."))
	return deal


def _row(deal, contact: str):
	for row in deal.get("related_parties"):
		if row.contact == contact:
			return row
	frappe.throw(_("This person is not a related party of this client."))


@frappe.whitelist()
def get_related_parties(client: str) -> list[dict]:
	"""The client's related parties with each contact's mobile and email, for the tab's table."""
	deal = _client(client, "read")
	rows = deal.get("related_parties")
	details = {
		c.name: c
		for c in frappe.get_list(
			"Contact",
			filters={"name": ["in", [r.contact for r in rows] or [""]]},
			fields=["name", "mobile_no", "email_id"],
		)
	}
	return [
		{
			"contact": r.contact,
			"contact_name": r.contact_name or r.contact,
			"signing_authority": r.signing_authority,
			"mobile_no": details.get(r.contact, {}).get("mobile_no"),
			"email_id": details.get(r.contact, {}).get("email_id"),
		}
		for r in rows
	]


@frappe.whitelist()
def add_related_party(
	client: str,
	signing_authority: str,
	contact: str | None = None,
	first_name: str | None = None,
	last_name: str | None = None,
	email: str | None = None,
	mobile: str | None = None,
) -> str:
	"""Add a related party: an existing contact, or a new contact made from the given details.
	If the client cannot be saved, the new contact is rolled back with it."""
	deal = _client(client, "write")
	if signing_authority not in SIGNING_AUTHORITIES:
		frappe.throw(_("Choose Sole or Joint signing authority."))
	if not contact and not (first_name or "").strip():
		frappe.throw(_("Enter the person's first name, or choose an existing contact."))
	frappe.db.savepoint("ajyad_add_related_party")
	try:
		contact = contact or _new_contact(first_name, last_name, email, mobile)
		deal.append("related_parties", {"contact": contact, "signing_authority": signing_authority})
		deal.save()
	except Exception:
		frappe.db.rollback(save_point="ajyad_add_related_party")
		raise
	return contact


def _new_contact(first_name, last_name, email, mobile) -> str:
	new = frappe.new_doc("Contact")
	new.first_name = first_name.strip()
	new.last_name = (last_name or "").strip()
	if email:
		new.append("email_ids", {"email_id": email.strip(), "is_primary": 1})
	if mobile:
		new.append("phone_nos", {"phone": mobile.strip(), "is_primary_mobile_no": 1})
	new.insert()
	return new.name


@frappe.whitelist()
def set_signing_authority(client: str, contact: str, signing_authority: str):
	deal = _client(client, "write")
	_row(deal, contact).signing_authority = signing_authority
	deal.save()


@frappe.whitelist()
def remove_related_party(client: str, contact: str):
	deal = _client(client, "write")
	deal.remove(_row(deal, contact))
	deal.save()
