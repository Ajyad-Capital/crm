# Copyright (c) 2026, Ajyad Capital and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder import Case
from frappe.utils import add_days, getdate, nowdate

from crm.api.client import sync_funded_and_traded

# A document expiring within this many days counts as Expiring Soon
EXPIRING_SOON_DAYS = 30


class CRMClient(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		account_id: DF.Data | None
		client_id: DF.Data | None
		created_date: DF.Date | None
		document_status: DF.Literal["", "Valid", "Expiring Soon", "Expired", "Missing"]
		email: DF.Data | None
		exit_point: DF.Data | None
		expiring_documents: DF.Literal["", "ID Card", "Passport", "Both"]
		full_name: DF.Data
		funded: DF.Check
		id_card_expiry: DF.Date | None
		id_card_number: DF.Data | None
		image: DF.AttachImage | None
		next_expiry: DF.Date | None
		passport_expiry: DF.Date | None
		passport_number: DF.Data | None
		phone: DF.Data | None
		reminders_done_for: DF.Data | None
		status: DF.Literal["", "Approved", "Rejected", "Pending", "Blocked"]
		traded: DF.Check
		type: DF.Literal["", "Employee", "Client"]
	# end: auto-generated types

	@property
	def client_id(self):
		"""The auto-generated record ID (CLT-#####), as a field so layouts can show it."""
		return self.name

	@staticmethod
	def default_list_data():
		columns = [
			{"label": "Name", "type": "Data", "key": "full_name", "width": "17rem"},
			{"label": "Email", "type": "Data", "key": "email", "width": "12rem"},
			{"label": "Phone", "type": "Data", "key": "phone", "width": "12rem"},
			{"label": "Account ID", "type": "Data", "key": "account_id", "width": "12rem"},
			{"label": "Type", "type": "Select", "key": "type", "width": "8rem"},
			{"label": "Status", "type": "Select", "key": "status", "width": "8rem"},
			{"label": "Created Date", "type": "Date", "key": "created_date", "width": "10rem"},
			{"label": "Last Modified", "type": "Datetime", "key": "modified", "width": "8rem"},
		]
		rows = [
			"name",
			"full_name",
			"image",
			"email",
			"phone",
			"account_id",
			"type",
			"status",
			"created_date",
			"modified",
		]
		return {"columns": columns, "rows": rows}

	def validate(self):
		self.validate_unique_identifiers()
		sync_funded_and_traded(self)
		self.next_expiry, self.document_status, self.expiring_documents = get_document_status(
			self.id_card_expiry, self.passport_expiry
		)

	def validate_unique_identifiers(self):
		"""Email and Account ID identify a client, so neither can be shared between clients.

		Checked with a readable message before the database's unique index would object. Only
		when the value is new or changed, so existing duplicates don't block unrelated edits.
		"""
		for fieldname, label in (("email", _("Email")), ("account_id", _("Account ID"))):
			value = self.get(fieldname)
			if not value or not (self.is_new() or self.has_value_changed(fieldname)):
				continue

			duplicate = frappe.db.exists("CRM Client", {fieldname: value, "name": ["!=", self.name]})
			if duplicate:
				frappe.throw(
					_("{0} {1} is already used by client {2}").format(label, value, duplicate),
					frappe.DuplicateEntryError,
				)


def get_document_status(id_card_expiry, passport_expiry, today=None):
	"""Return (next expiry, document status, expiring documents) for a client's two expiry dates.

	A document is expired the day after its expiry date. A client with neither date is Missing; with
	one date, the status follows that date alone. Must agree with `update_document_statuses`.
	"""
	today = getdate(today or nowdate())
	soon = add_days(today, EXPIRING_SOON_DAYS)
	expiries = {
		document: getdate(value)
		for document, value in (("ID Card", id_card_expiry), ("Passport", passport_expiry))
		if value
	}
	if not expiries:
		return None, "Missing", ""

	next_expiry = min(expiries.values())
	if next_expiry < today:
		status = "Expired"
	elif next_expiry <= soon:
		status = "Expiring Soon"
	else:
		status = "Valid"

	due = [document for document, expiry in expiries.items() if expiry <= soon]
	expiring = "Both" if len(due) == 2 else (due[0] if due else "")
	return next_expiry, status, expiring


def update_document_statuses(today=None):
	"""Recompute the document status of every client, as the passing days change it (daily job).

	Bulk updates rather than saving each client, so it stays fast however many clients there are,
	and leaves `modified` alone. Must agree with `get_document_status`.
	"""
	today = getdate(today or nowdate())
	soon = add_days(today, EXPIRING_SOON_DAYS)
	client = frappe.qb.DocType("CRM Client")
	id_card, passport = client.id_card_expiry, client.passport_expiry

	frappe.qb.update(client).set(
		client.next_expiry,
		Case()
		.when(id_card.isnull(), passport)
		.when(passport.isnull() | (id_card <= passport), id_card)
		.else_(passport),
	).run()

	frappe.qb.update(client).set(
		client.document_status,
		Case()
		.when(client.next_expiry.isnull(), "Missing")
		.when(client.next_expiry < today, "Expired")
		.when(client.next_expiry <= soon, "Expiring Soon")
		.else_("Valid"),
	).set(
		client.expiring_documents,
		Case()
		.when((id_card <= soon) & (passport <= soon), "Both")
		.when(id_card <= soon, "ID Card")
		.when(passport <= soon, "Passport")
		.else_(""),
	).run()
