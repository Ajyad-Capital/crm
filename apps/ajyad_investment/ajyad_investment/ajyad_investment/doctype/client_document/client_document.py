# Copyright (c) 2026, Ajyad Capital

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

# Which link each kind of document needs (spec 4.7). "All" documents need at least one link.
REQUIRED_LINK = {
	"Person": ("contact", "Contact"),
	"Company": ("organization", "Organization"),
	"Subscription": ("subscription", "Subscription"),
}
OWNER_LINKS = ("contact", "organization", "client", "subscription")


class ClientDocument(Document):
	def validate(self):
		self.validate_owner_link()
		self.validate_file_is_private()

	def validate_owner_link(self):
		applies_to = frappe.db.get_value("Client Document Type", self.document_type, "applies_to")
		if applies_to in REQUIRED_LINK:
			fieldname, label = REQUIRED_LINK[applies_to]
			if not self.get(fieldname):
				frappe.throw(
					_("A {0} document needs a {1}.").format(_(applies_to), _(label)),
					frappe.MandatoryError,
				)
		elif not any(self.get(f) for f in OWNER_LINKS):
			frappe.throw(
				_("Link this document to a contact, an organization or a client."),
				frappe.MandatoryError,
			)

	def validate_file_is_private(self):
		if self.file and not self.file.startswith("/private/files/"):
			frappe.throw(_("Client documents must be uploaded as private files."))


def mark_expired_documents():
	"""Daily job: Valid documents past their expiry date become Expired."""
	names = frappe.get_all(
		"Client Document",
		filters={"status": "Valid", "expiry_date": ["<", getdate(today())]},
		pluck="name",
	)
	for name in names:
		try:
			doc = frappe.get_doc("Client Document", name)
			doc.status = "Expired"
			doc.save(ignore_permissions=True)
		except Exception:
			# Log the record name only, never field values.
			frappe.log_error(title=f"Could not mark {name} as expired", reference_doctype="Client Document")
