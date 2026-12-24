import frappe


def execute():
	"""Related parties moved from a tab inside the Client details to their own page tab in /crm."""
	for fieldname in ("ajyad_related_parties_section", "related_parties_html"):
		frappe.delete_doc("Custom Field", f"CRM Deal-{fieldname}", ignore_missing=True, force=True)
	from ajyad_investment.crm_layouts import _remove_old_tabs

	_remove_old_tabs("CRM Deal")
