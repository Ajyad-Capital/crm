"""Bank accounts hold their own bank name, country and SWIFT code (owner's field list), so the
separate Client Bank list goes. Copy each account's bank details from it, give each account a
holder name (the client's name until someone corrects it), and turn the Primary and Verified
checkboxes into Yes/No."""

import frappe

TABLE = "`tabClient Bank Account`"


def execute():
	if not frappe.db.table_exists("Client Bank Account"):
		return
	if frappe.db.has_column("Client Bank Account", "bank") and frappe.db.table_exists("Client Bank"):
		frappe.db.sql(
			f"""update {TABLE} a join `tabClient Bank` b on b.name = a.bank
			set a.swift_code = coalesce(nullif(a.swift_code, ''), b.swift_code),
				a.bank_name = coalesce(nullif(a.bank_name, ''), b.bank_name),
				a.country = coalesce(nullif(a.country, ''), b.country)"""
		)
	frappe.db.sql(
		f"""update {TABLE} a join `tabCRM Deal` d on d.name = a.parent
		set a.account_holder_name = d.client_name
		where ifnull(a.account_holder_name, '') = '' and a.parenttype = 'CRM Deal'"""
	)
	for field in ("is_primary", "is_verified"):
		frappe.db.sql(
			f"""update {TABLE} set {field} = if({field} in ('1', 'Yes'), 'Yes', 'No')"""  # noqa: S608
		)
	frappe.delete_doc("DocType", "Client Bank", force=True, ignore_missing=True)
