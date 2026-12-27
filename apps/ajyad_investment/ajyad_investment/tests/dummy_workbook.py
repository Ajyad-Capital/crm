"""A dummy client workbook built in code (spec 11): never copied from the real file.

Every name, number and IBAN here is invented. Rows follow the real layout: headers in row 4,
hints in row 5, an example in row 6, data from row 7, and a tracker under the Client Master rows.
"""

import datetime
import os

from openpyxl import Workbook
from openpyxl.utils import column_index_from_string

from ajyad_investment.currency import get_system_currency
from ajyad_investment.importer import config
from ajyad_investment.tests.utils import dummy_iban

PRODUCT = "Dummy Import Fund"
MANAGER = "Dummy Manager Name"
CIFS = ("80001", "80002", "80003", "80004")


def rows():
	d = datetime.date
	currency = get_system_currency()
	return {
		config.CLIENT_MASTER: [
			{"A": 80001, "B": "Individual", "C": "Dummy Import Person A", "D": MANAGER, "F": "Active", "G": d(2024, 1, 15), "I": "Email", "K": "Quarterly", "L": "Referral"},
			{"A": "80002", "B": "Joint ", "C": "Dummy Import Joint B & Dummy Import Joint C", "D": MANAGER, "F": "Dormant"},
			{"A": "80003", "B": "Corporate", "C": "Dummy Import Company D", "D": "  dummy manager   name ", "F": "Active", "M": "Dummy remark"},
			{"A": "80004", "B": "Endownment ", "C": "Dummy Import Endowment G", "D": MANAGER, "F": "N/A"},
		],
		config.INDIVIDUALS: [
			{
				# Blank client reference: matched to Client Master by full legal name.
				"B": "Mr", "F": " Dummy Import Person A ", "H": d(1980, 5, 1), "J": "Bahraini",
				"L": "900000001", "M": d(2031, 1, 1), "O": "DP0000001", "P": "Bahrain", "Q": d(2020, 1, 1),
				"R": "+973", "S": "973 3000 0001", "T": "3000 0002", "V": "dummy.import.a@example.com",
				"Y": "Dummy Road 1", "Z": "Manama ", "AA": "Bahrain", "AB": "PO Box 0001",
				"AC": "Employed", "AI": "Salary", "AJ": "Bahrain", "AK": "DUMMYTAX1",
				"AL": "No", "AM": "no", "AO": "Accredited Investor", "AP": "No", "AQ": "Dummy Import Owner H",
			},
			{"A": "80002", "F": "Dummy Import Joint B", "J": "Bahrain", "R": "973", "S": "30000003", "Y": "Dummy Road 2", "Z": "Riffa", "AA": "Bahrain", "AP": "Yes"},
			{"A": "80002", "F": "Dummy Import Joint C", "J": "India", "O": "DP0000002", "Q": d(2032, 6, 30)},
		],
		config.CORPORATES: [
			{
				"A": "80003", "B": "Dummy Import Company D", "D": "W.L.L.", "E": "DCR-0001", "H": d(2030, 12, 31),
				"F": "Bahrain", "I": "Dummy trading", "J": "Dummy Tower 3", "K": "Manama", "L": "Bahrain",
				"M": "Dummy Import Director E", "N": "Director", "O": "+973 3000 0004", "P": "dummy.import.e@example.com",
				"Q": "No", "S": "No", "V": "Business profits", "W": "Bahrain", "Y": "Active NFE",
			},
			{"A": "Dummy Import Endowment G", "B": "Dummy Import Endowment G", "D": "Foundation", "F": "Bahrain", "M": "Dummy Import Trustee I", "N": "Trustee"},
		],
		config.RELATED_PARTIES: [
			{"A": "80003", "B": "Director & UBO", "C": "Dummy Import Director E", "D": "Bahrain", "F": "900000005", "H": 0.6},
			{"A": "80003", "B": "Signatory", "C": "Dummy Import Signatory F", "J": "Sole", "L": "dummy.import.f@example.com"},
			{"A": "80003", "B": "Shareholder"},  # no person named: skipped with a warning
			{"A": "80004", "B": "Director", "C": "Dummy Import Trustee I"},
		],
		config.BANKS: [
			{"A": "80001", "B": "Dummy Bank", "C": "Bahrain", "D": "Dummy Import Person A", "E": " " + dummy_iban("00000000080001"), "F": " DUMYBHBM ", "G": currency, "H": "Yes", "I": "No"},
			{"A": "80003", "B": "Dummy Bank", "C": "Bahrain", "D": "Dummy Import Company D", "E": dummy_iban("00000000080003"), "F": "DUMYBHBM", "G": f" {currency.lower()} ", "H": "Yes", "I": "Yes", "J": "Call-back", "K": d(2025, 3, 1), "L": MANAGER},
		],
		config.KYC: [
			{"A": "80001", "B": "Low", "C": "Dummy phase 2 note", "K": "Completed", "L": "Completed", "M": "Pending"},
			{"A": "80003", "B": "Medium", "L": "Completed"},
		],
		config.INVESTMENTS: [
			{"A": "80001", "B": PRODUCT, "C": "Real Estate", "D": 100000, "F": currency, "G": d(2026, 4, 1), "H": "Yes", "N": "Active"},
			{"A": "80003", "B": PRODUCT, "D": "250,000", "F": currency, "G": d(2026, 4, 15), "N": "Active", "O": d(2029, 12, 31)},
		],
		config.CHECKLIST: [
			{"A": "80001", "B": "Completed", "C": "Completed", "D": "Pending", "I": "Completed", "K": "Completed", "G": d(2020, 1, 1), "T": "Dummy/Folder/A"},
			{"A": "80002", "D": "Missing"},
			{"A": "80003", "L": "Completed", "M": "Completed", "P": "Pending", "S": d(2031, 1, 1)},
		],
	}


TRANSACTIONS = [
	["cif", "product", "credit_date", "amount", "bank_reference"],
	["80001", PRODUCT, "2026-05-01", "60000", "DUMMY-REF-1"],
	["80003", PRODUCT, "2026-05-08", "250000", "DUMMY-REF-2"],
]


def build(folder, change=None):
	"""Write the workbook, users file and transactions file into `folder`. `change(rows)` may edit rows."""
	data = rows()
	if change:
		change(data)
	workbook = Workbook()
	workbook.remove(workbook.active)
	for tab, headers in config.HEADERS.items():
		sheet = workbook.create_sheet(tab)
		sheet.cell(1, 1, f"{tab} (dummy data)")
		for column, header in headers.items():
			index = column_index_from_string(column)
			sheet.cell(config.HEADER_ROW, index, header)
			sheet.cell(config.HEADER_ROW + 1, index, "hint")
			sheet.cell(config.HEADER_ROW + 2, index, "example")
		for offset, row in enumerate(data.get(tab, [])):
			for column, value in row.items():
				sheet.cell(config.FIRST_DATA_ROW + offset, column_index_from_string(column), value)
		if tab == config.CLIENT_MASTER:
			tracker = config.FIRST_DATA_ROW + len(data[tab]) + 2
			sheet.cell(tracker, 1, "Tracker")
			sheet.cell(tracker + 1, 2, "Not a client row")
	paths = {
		"path": os.path.join(folder, "dummy_clients.xlsx"),
		"user_map": os.path.join(folder, "users.csv"),
		"transactions": os.path.join(folder, "transactions.csv"),
	}
	workbook.save(paths["path"])
	with open(paths["user_map"], "w") as f:
		f.write(f"name,user\n{MANAGER},Administrator\n")
	with open(paths["transactions"], "w") as f:
		f.write("\n".join(",".join(r) for r in TRANSACTIONS) + "\n")
	return paths
