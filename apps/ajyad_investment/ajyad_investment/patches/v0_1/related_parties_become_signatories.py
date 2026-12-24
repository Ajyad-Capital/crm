import frappe


def execute():
	"""Related parties became rows of the client (contact and signing authority). The old table (its
	own documents with roles) is dropped before the sync, which recreates it as a child table: Frappe
	does not add the child-table columns to an existing table. Nothing had been imported on a company
	site when this changed; the import loads the new shape."""
	if frappe.db.table_exists("Related Party") and not frappe.db.has_column("Related Party", "parent"):
		frappe.db.sql_ddl("drop table `tabRelated Party`")
		frappe.reload_doc("ajyad_investment", "doctype", "related_party", force=True)
	frappe.delete_doc("DocType", "Related Party Role", force=True, ignore_missing=True)
