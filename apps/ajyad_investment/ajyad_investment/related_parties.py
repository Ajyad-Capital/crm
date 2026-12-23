"""Related party rules (spec 4.5) and the client minimums that depend on them (4.1, 3.1)."""

import frappe
from frappe import _
from frappe.utils import flt

SIGNATORY = "Authorised Signatory"
SHAREHOLDER = "Shareholder"
UBO = "UBO"
ROLES = (SIGNATORY, "Director", SHAREHOLDER, UBO, "Authorised to Receive Information")
COMPANY_TYPES = ("Corporate", "Trust", "Endowment")
PERSON_TYPES = ("Individual", "Joint")


def row_problems(contact, roles, ownership_percent, signing_authority, label) -> list[str]:
	"""Problems with one related party, whether a saved record or a row on the conversion form."""
	problems = []
	if not contact:
		problems.append(_("{0}: choose a contact.").format(label))
	if not roles:
		problems.append(_("{0}: add at least one role.").format(label))
	if len(roles) != len(set(roles)):
		problems.append(_("{0}: a role is listed more than once.").format(label))
	if any(role not in ROLES for role in roles):
		problems.append(_("{0}: unknown role.").format(label))
	if ownership_percent is not None and not 0 <= flt(ownership_percent) <= 100:
		problems.append(_("{0}: ownership must be from 0 to 100%.").format(label))
	if SIGNATORY in roles and signing_authority not in ("Sole", "Joint"):
		problems.append(_("{0}: an Authorised Signatory needs Sole or Joint signing authority.").format(label))
	return problems


def form_rows_problems(rows: list[dict], client_type: str) -> list[str]:
	"""Problems with the related parties entered on the conversion form, listed together."""
	problems = []
	contacts = []
	shareholding = 0.0
	for i, row in enumerate(rows, start=1):
		roles = role_names(row.get("roles"))
		problems += row_problems(
			row.get("contact"),
			roles,
			row.get("ownership_percent"),
			row.get("signing_authority"),
			_("Related party {0}").format(i),
		)
		contacts.append(row.get("contact"))
		if SHAREHOLDER in roles:
			shareholding += flt(row.get("ownership_percent"))
	if len([c for c in contacts if c]) != len({c for c in contacts if c}):
		problems.append(_("A contact appears more than once among the related parties."))
	if shareholding > 100:
		problems.append(_("Shareholder ownership totals more than 100%."))
	if client_type in COMPANY_TYPES and not rows:
		problems.append(_("A {0} client needs at least one related party.").format(_(client_type)))
	return problems


def role_names(roles) -> list[str]:
	return [r if isinstance(r, str) else r.get("role") for r in roles or []]


def client_minimum_problems(client) -> list[str]:
	"""A company client needs a related party; a person client not investing on its own behalf needs a UBO."""
	problems = []
	parties = frappe.get_all("Related Party", filters={"client": client.name}, pluck="name")
	if client.client_type in COMPANY_TYPES and not parties:
		problems.append(_("A {0} client needs at least one related party.").format(_(client.client_type)))
	if (
		client.client_type in PERSON_TYPES
		and client.get("investing_on_own_behalf") == "No"
		and not parties_with_role(parties, UBO)
	):
		problems.append(_("A client not investing on its own behalf needs a related party with the UBO role."))
	return problems


def parties_with_role(parties: list[str], role: str) -> list[str]:
	if not parties:
		return []
	return frappe.get_all(
		"Related Party Role",
		filters={"parenttype": "Related Party", "parent": ["in", parties], "role": role},
		pluck="parent",
		distinct=True,
	)
