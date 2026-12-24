"""Files attached to client records are always private (spec 8)."""

PRIVATE_DOCTYPES = {
	"CRM Lead",
	"CRM Deal",
	"Contact",
	"CRM Organization",
	"Client Document",
	"Related Party",
	"Investment Product",
	"Client Subscription",
	"Investment Transaction",
}
# Pictures shown in the CRM (a contact's photo, an organization's logo) may stay public.
PICTURE_FIELDS = {"image", "organization_logo"}


def make_private(doc, method=None):
	"""after_insert: Frappe writes the file during its own before_insert, before any app hook runs.

	So a file saved as public is switched afterwards; Frappe moves it to the private folder.
	"""
	if doc.is_folder or doc.is_private:
		return
	if doc.attached_to_doctype in PRIVATE_DOCTYPES and doc.attached_to_field not in PICTURE_FIELDS:
		doc.is_private = 1
		doc.save(ignore_permissions=True)
