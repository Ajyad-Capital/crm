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
	{"dt": "Role", "filters": [["role_name", "in", ["Compliance"]]]},
	# Prospects and Clients everywhere a user looks (spec 7); see scripts/generate_translations.py
	{"dt": "Translation", "filters": [["name", "like", "ajyad-en-%"]]},
]

before_install = "ajyad_investment.install.before_install"
after_install = "ajyad_investment.install.after_install"
after_migrate = "ajyad_investment.install.after_migrate"

# The Contact page's Clients tab also lists clients the person is a related party of.
override_whitelisted_methods = {
	"crm.api.contact.get_linked_deals": "ajyad_investment.overrides.contact.get_linked_deals",
	# Labels must show for users with no language set.
	"crm.api.get_translations": "ajyad_investment.overrides.translations.get_translations",
}

# CRM limits non-managers to their own prospects and clients; Compliance must read all (section 8).
before_request = ["ajyad_investment.permissions.exempt_compliance_from_crm_visibility"]
before_job = ["ajyad_investment.permissions.exempt_compliance_from_crm_visibility"]

_OC = "ajyad_investment.organization_contacts"
_RULES = "ajyad_investment.client_rules"

extend_doctype_class = {
	"CRM Deal": ["ajyad_investment.overrides.list_columns.ClientList"],
	"CRM Lead": ["ajyad_investment.overrides.list_columns.ProspectList"],
}

_LIST = "ajyad_investment.client_list"

doc_events = {
	"File": {
		"after_insert": "ajyad_investment.files.make_private",
	},
	"CRM Organization": {
		"validate": [
			f"{_OC}.validate_organization",
			f"{_RULES}.validate_organization_keeps_clients_complete",
		],
		"on_update": [
			f"{_OC}.sync_company_name_from_organization",
			f"{_RULES}.update_names_for_organization",
			f"{_LIST}.on_organization_change",
		],
		"after_rename": [
			f"{_OC}.rename_company_name",
			f"{_RULES}.update_names_for_organization",
		],
	},
	"Contact": {
		"on_update": [
			f"{_OC}.sync_organization_from_contact",
			f"{_RULES}.update_names_for_contact",
			f"{_LIST}.on_contact_change",
		],
	},
	"Client Subscription": {
		"on_update": f"{_LIST}.on_subscription_change",
		"after_delete": f"{_LIST}.on_subscription_change",
	},
	"CRM Deal": {
		"before_insert": "ajyad_investment.conversion.block_standard_conversion",
		"validate": [
			"ajyad_investment.cif.validate_cif",
			f"{_RULES}.validate_client",
			"ajyad_investment.bank_accounts.validate_bank_accounts",
			"ajyad_investment.related_parties.validate_related_parties",
			f"{_LIST}.set_client_columns",
		],
	},
	"CRM Lead": {
		"before_validate": f"{_RULES}.fill_prospect_standard_fields",
		"validate": f"{_RULES}.validate_prospect",
	},
}

scheduler_events = {
	"daily": [
		"ajyad_investment.ajyad_investment.doctype.client_document.client_document.mark_expired_documents",
	],
}
