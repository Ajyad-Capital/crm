# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from ajyad_investment.client_rules import throw_problems
from ajyad_investment.related_parties import (
	COMPANY_TYPES,
	SHAREHOLDER,
	UBO,
	parties_with_role,
	row_problems,
)


class RelatedParty(Document):
	def validate(self):
		problems = row_problems(
			self.contact, self.role_list(), self.ownership_percent, self.signing_authority, _("Related party")
		)
		others = self.other_parties()

		if frappe.db.exists("Related Party", {"client": self.client, "contact": self.contact, "name": ["!=", self.name]}):
			problems.append(
				_("This contact is already a related party of this client. Add roles to that record instead.")
			)

		if SHAREHOLDER in self.role_list():
			shareholders = parties_with_role(others, SHAREHOLDER)
			held = sum(flt(v) for v in frappe.get_all(
				"Related Party", filters={"name": ["in", shareholders or [""]]}, pluck="ownership_percent"
			))
			if held + flt(self.ownership_percent) > 100:
				problems.append(_("Shareholder ownership for this client would total more than 100%."))

		if not self.is_new() and UBO not in self.role_list() and self.ubo_required() and not parties_with_role(others, UBO):
			problems.append(_("This client is not investing on its own behalf, so it must keep a UBO."))

		throw_problems(problems)

	def on_trash(self):
		others = self.other_parties()
		client_type = frappe.db.get_value("CRM Deal", self.client, "client_type")
		if client_type in COMPANY_TYPES and not others:
			frappe.throw(_("A {0} client must keep at least one related party.").format(_(client_type)))
		if UBO in self.role_list() and self.ubo_required() and not parties_with_role(others, UBO):
			frappe.throw(_("This client is not investing on its own behalf, so it must keep a UBO."))

	def role_list(self) -> list[str]:
		return [row.role for row in self.roles or []]

	def other_parties(self) -> list[str]:
		return frappe.get_all(
			"Related Party", filters={"client": self.client, "name": ["!=", self.name]}, pluck="name"
		)

	def ubo_required(self) -> bool:
		return frappe.db.get_value("CRM Deal", self.client, "investing_on_own_behalf") == "No"
