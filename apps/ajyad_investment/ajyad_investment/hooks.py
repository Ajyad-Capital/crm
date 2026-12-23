app_name = "ajyad_investment"
app_title = "Ajyad Investment"
app_publisher = "Ajyad Capital"
app_description = "Investment team CRM for Ajyad Capital, built on Frappe CRM"
app_license = "Proprietary"

# Customizations sit on top of Frappe CRM; never edit the frappe or crm apps.
required_apps = ["crm"]

# Synced on install-app and migrate, so a fresh site rebuilds without manual setup.
fixtures = [
	{"dt": "Custom Field", "filters": [["module", "=", "Ajyad Investment"]]},
	{"dt": "Property Setter", "filters": [["module", "=", "Ajyad Investment"]]},
	"Client Document Type",
]

doc_events = {
	"CRM Organization": {
		"validate": "ajyad_investment.organization_contacts.validate_organization",
		"on_update": "ajyad_investment.organization_contacts.sync_company_name_from_organization",
		"after_rename": "ajyad_investment.organization_contacts.rename_company_name",
	},
	"Contact": {
		"on_update": "ajyad_investment.organization_contacts.sync_organization_from_contact",
	},
}

scheduler_events = {
	"daily": [
		"ajyad_investment.ajyad_investment.doctype.client_document.client_document.mark_expired_documents",
	],
}
