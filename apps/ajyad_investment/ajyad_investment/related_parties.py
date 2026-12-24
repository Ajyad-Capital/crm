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
