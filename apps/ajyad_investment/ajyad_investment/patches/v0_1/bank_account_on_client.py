"""One bank account per client, kept on the client (owner's decision): copy each client's
account from the old Bank Accounts table onto the client (the primary one, else the first), then
remove the table and its DocType."""

import frappe
from frappe.utils.fixtures import sync_fixtures

OLD = "Client Bank Account"
MOVED = {
	"bank_name": "bank_name",
	"bank_country": "country",
	"account_holder_name": "account_holder_name",
	"iban": "iban",
	"swift_code": "swift_code",
	"account_currency": "currency",
	"primary_account": "is_primary",
	"bank_verified": "is_verified",
	"verification_method": "verification_method",
	"verification_date": "verification_date",
	"verified_by": "verified_by",
	"allow_shared_iban": "allow_shared_iban",
	"shared_iban_allowed_by": "shared_iban_allowed_by",
}


def execute():
	sync_fixtures("ajyad_investment")  # the client's new bank fields, before copying into them
	if frappe.db.table_exists(OLD):
		columns = [c for c in MOVED.values() if frappe.db.has_column(OLD, c)]
		rows = frappe.db.sql(
			f"""select parent, {", ".join(f"`{c}`" for c in columns)} from `tab{OLD}`
			where parenttype = 'CRM Deal' and parentfield = 'bank_accounts'
			order by parent, is_primary = 'Yes' desc, idx""",  # noqa: S608
			as_dict=True,
		)
		done, extra = set(), 0
		for row in rows:
			if row.parent in done:
				extra += 1
				continue
			done.add(row.parent)
			values = {new: row.get(old) for new, old in MOVED.items() if old in columns}
			frappe.db.set_value("CRM Deal", row.parent, values, update_modified=False)
		if extra:
			print(f"Bank accounts: {extra} extra account(s) not moved; each client keeps one.")
	frappe.delete_doc("Custom Field", "CRM Deal-bank_accounts", force=True, ignore_missing=True)
	frappe.delete_doc("DocType", OLD, force=True, ignore_missing=True)
	frappe.db.sql_ddl(f"drop table if exists `tab{OLD}`")
