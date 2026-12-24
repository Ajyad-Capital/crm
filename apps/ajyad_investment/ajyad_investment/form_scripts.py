"""Keep the /crm page scripts (CRM Form Script records) in step with page_scripts/*.js."""

import frappe

SCRIPTS = {
	"Ajyad Prospect": ("CRM Lead", "prospect.js"),
	"Ajyad Client": ("CRM Deal", "client.js"),
}


def script_source(filename: str) -> str:
	return frappe.read_file(frappe.get_app_path("ajyad_investment", "page_scripts", filename))


def sync_form_scripts():
	for name, (doctype, filename) in SCRIPTS.items():
		doc = (
			frappe.get_doc("CRM Form Script", name)
			if frappe.db.exists("CRM Form Script", name)
			else frappe.new_doc("CRM Form Script")
		)
		if doc.is_new():
			doc.name = name
		doc.update({"dt": doctype, "view": "Form", "enabled": 1, "script": script_source(filename)})
		doc.flags.name_set = True
		doc.save(ignore_permissions=True)
