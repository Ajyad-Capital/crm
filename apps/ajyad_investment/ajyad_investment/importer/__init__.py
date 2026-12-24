"""Import the existing clients from the workbook (spec 9).

    bench --site <site> execute ajyad_investment.importer.run --kwargs "{'path': '/path/workbook.xlsx', 'user_map': '/path/users.csv', 'transactions': '/path/transactions.csv', 'dry_run': True}"

- dry_run is True by default: everything is checked and saved inside the transaction, then rolled back.
- One transaction: if any row has an error, everything is rolled back and nothing is saved.
- Problems are printed as tab, row and column. Cell values are never printed.
- Safe to run again: records are matched by CIF, IBAN, document number and similar keys.
- Products must exist before the import; Funds Added transactions come from transactions.csv.

This module never commits: `bench execute` commits after `run` returns without an error.
"""

import frappe


class ImportFailed(frappe.ValidationError):
	pass


def run(path, dry_run=True, user_map=None, transactions=None, headers=None):
	from ajyad_investment.importer.steps import Importer
	from ajyad_investment.importer.workbook import Report, open_workbook, read_user_map

	dry_run = dry_run not in (False, 0, "0", "false", "False")
	report = Report()
	flags = {"in_ajyad_import": True, "mute_emails": True}
	previous = {k: frappe.flags.get(k) for k in flags}
	frappe.flags.update(flags)
	try:
		overrides = frappe.parse_json(frappe.read_file(headers)) if headers else None
		sheets = open_workbook(path, report, overrides)
		if sheets is not None:
			Importer(sheets, report, read_user_map(user_map), transactions).run()
	except Exception:
		frappe.db.rollback()
		raise
	finally:
		frappe.flags.update(previous)

	result = report.as_dict()
	result["saved"] = not dry_run and not report.errors
	if report.errors or dry_run:
		frappe.db.rollback()
	print_report(result, dry_run)
	if report.errors and not dry_run:
		raise ImportFailed(f"Import failed with {len(report.errors)} errors; nothing was saved.")
	return result


def print_report(result, dry_run):
	print("Dry run: nothing saved." if dry_run else ("Saved." if result["saved"] else "Nothing saved."))
	for key, count in result["counts"].items():
		print(f"  {key}: {count}")
	for title in ("errors", "warnings"):
		print(f"{title.title()}: {len(result[title])}")
		for line in result[title]:
			print(f"  - {line}")
