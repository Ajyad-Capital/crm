"""Made-up demo data for a development site, in the real client workbook's layout.

Everything here is invented: no value comes from the real workbook, which is never opened
(spec section 1). Names carry the word "Dummy", emails use example.com, IBANs use the made-up
bank code DUMY, and CIFs are in the 71xxx range. The data goes through the real importer, so
the site looks and behaves as it will after the owner's own import.

Run on a development site only (the site must have allow_tests set):

    bench --site ajyad-test.localhost execute ajyad_investment.demo.load
"""

import datetime
import os
import random
import tempfile

import frappe
from openpyxl import Workbook
from openpyxl.utils import column_index_from_string

from ajyad_investment.currency import get_system_currency
from ajyad_investment.importer import config

MANAGER = "Dummy Relationship Manager"
FIRST_CIF = 71001

# name, asset class, annual return %, day count basis, distribution frequency, status, closing date,
# maturity date. Every amount is in the system currency (spec 5).
PRODUCTS = [
	("Dummy Gulf Real Estate Fund I", "Real Estate", 8, 360, "Quarterly", "Open", "2024-06-30", "2029-06-30"),
	("Dummy Private Credit Note II", "Private Debt", 9.5, 360, "Quarterly", "Open", "2025-03-31", "2028-03-31"),
	("Dummy GCC Growth Equity III", "Private Equity", 12, 365, "Annual", "Closed", "2023-12-31", "2030-12-31"),
	("Dummy Bahrain Income Fund", "Real Estate", 7, 360, "Quarterly", "Open", "2024-12-31", "2031-12-31"),
]

FIRST_NAMES = [
	"Layla", "Omar", "Noor", "Yousef", "Mariam", "Khalid", "Huda", "Faisal", "Reem", "Hassan",
	"Sara", "Ali", "Dana", "Tariq", "Lina", "Salman", "Amna", "Rashid", "Hala", "Nasser",
	"Priya", "Arjun", "Fatima", "James", "Aisha", "Karim", "Zainab", "Majid",
]
FEMALE = {"Layla", "Noor", "Mariam", "Huda", "Reem", "Sara", "Dana", "Lina", "Amna", "Hala", "Priya", "Fatima", "Aisha", "Zainab"}
LAST_NAMES = [
	"Haddad", "Mansour", "Saleh", "Qasim", "Darwish", "Nasr", "Khoury", "Farouk", "Hamdan",
	"Zayed", "Rahman", "Sharif", "Kapoor", "Bishara", "Aziz", "Jaber",
]
COMPANY_WORDS = [
	"Al Noor Trading", "Pearl Coast Holdings", "Seef Logistics", "Delmon Ventures",
	"Muharraq Marine Services", "Gulf Bridge Contracting", "Juffair Hospitality",
]
TRUST_WORDS = ["Family Trust", "Heritage Trust", "Legacy Trust"]
ENDOWMENT_WORDS = ["Education Endowment", "Community Endowment"]

CITIES = {
	"Bahrain": ["Manama", "Riffa", "Muharraq", "Isa Town", "Hamad Town"],
	"Saudi Arabia": ["Riyadh", "Jeddah", "Al Khobar"],
	"United Arab Emirates": ["Dubai", "Abu Dhabi"],
	"Kuwait": ["Kuwait City"],
	"India": ["Mumbai", "Bengaluru"],
	"United Kingdom": ["London"],
}
NATIONALITIES = ["Bahraini", "Bahraini", "Bahraini", "Saudi", "Emirati", "Kuwaiti", "Indian", "British"]
NATIONALITY_COUNTRY = {
	"Bahraini": "Bahrain", "Saudi": "Saudi Arabia", "Emirati": "United Arab Emirates",
	"Kuwaiti": "Kuwait", "Indian": "India", "British": "United Kingdom",
}
BANKS = [("Dummy National Bank", "DUMYBHBM"), ("Dummy Gulf Bank", "DGLFBHBM"), ("Dummy Islamic Bank", "DISLBHBM")]

# How many clients of each type, in CIF order.
MIX = ["Individual"] * 12 + ["Joint"] * 4 + ["Corporate"] * 7 + ["Trust"] * 3 + ["Endowment"] * 2


def dummy_iban(number: int) -> str:
	"""A well-formed Bahrain-style IBAN for the made-up bank DUMY. Not a real account."""
	from ajyad_investment.iban import iban_check_digits

	bban = f"DUMY{number:014d}"
	return f"BH{iban_check_digits('BH', bban)}{bban}"


def rows(seed: int = 2026) -> tuple[dict, list]:
	"""The workbook's rows by tab, and the deposits (transactions.csv lines)."""
	rnd = random.Random(seed)
	d = datetime.date
	currency = get_system_currency()
	tabs = {tab: [] for tab in config.HEADERS}
	deposits = [["cif", "product", "credit_date", "amount", "bank_reference"]]
	names = iter(rnd.sample([(f, l) for f in FIRST_NAMES for l in LAST_NAMES], 120))
	companies, trusts, endowments = iter(COMPANY_WORDS), iter(TRUST_WORDS), iter(ENDOWMENT_WORDS)
	ref = 0

	def person(cif, primary=True):
		first, last = next(names)
		gender = "Female" if first in FEMALE else "Male"
		nationality = rnd.choice(NATIONALITIES)
		home = "Bahrain" if rnd.random() < 0.8 else NATIONALITY_COUNTRY[nationality]
		n = int(cif) * 10 + (0 if primary else 1)
		row = {
			"A": cif,
			"B": rnd.choice(["Mr", "Dr"] if gender == "Male" else ["Ms", "Mrs", "Dr"]),
			"C": f"Dummy {first}",
			"E": last,
			"F": f"Dummy {first} {last}",
			"G": gender,
			"H": d(rnd.randint(1955, 1995), rnd.randint(1, 12), rnd.randint(1, 28)),
			"J": nationality,
			"O": f"DP{n:07d}",
			"P": NATIONALITY_COUNTRY[nationality],
			"Q": d(rnd.randint(2027, 2034), rnd.randint(1, 12), 1),
			"R": "+973",
			"S": f"3000 {n % 10000:04d}",
			"V": f"dummy.{first.lower()}.{last.lower()}@example.com",
			"Y": f"Dummy Building {rnd.randint(1, 999)}, Road {rnd.randint(1, 99)}",
			"Z": rnd.choice(CITIES[home]),
			"AA": home,
			"AC": rnd.choice(["Employed", "Self-employed", "Business Owner", "Retired"]),
			"AD": f"Dummy Employer {rnd.randint(1, 40)}",
			"AE": rnd.choice(["Engineer", "Physician", "Consultant", "Banker", "Business owner"]),
			"AF": rnd.choice(["USD 100k–250k", "USD 250k–500k", "USD 500k–1M", "Above USD 1M"]),
			"AG": rnd.choice(["USD 1M–5M", "USD 5M–10M", "USD 10M–25M"]),
			"AH": rnd.choice(["Salary", "Business ownership", "Inheritance", "Investments"]),
			"AI": "Savings and investments",
			"AJ": home,
			"AL": "No",
			"AM": "Yes" if rnd.random() < 0.08 else "No",
			"AO": rnd.choice(["Accredited Investor", "Expert Investor"]),
		}
		if row["AM"] == "Yes":
			row["AN"] = "Dummy public role"
		if nationality == "Bahraini":
			row["L"] = f"9{n:08d}"[:9]
			row["M"] = d(rnd.randint(2027, 2032), rnd.randint(1, 12), 1)
		return row, row["F"]

	for i, client_type in enumerate(MIX):
		cif = str(FIRST_CIF + i)
		status = rnd.choices(["Active", "Dormant", "Suspended", "Closed"], [80, 10, 5, 5])[0]
		master = {
			"A": cif,
			"B": client_type,
			"D": MANAGER,
			"F": status,
			"G": d(rnd.randint(2019, 2025), rnd.randint(1, 12), rnd.randint(1, 28)),
			"H": f"DINV-{cif}",
			"I": rnd.choice(["Email", "Phone Call", "WhatsApp"]),
			"J": rnd.choice(["Email", "Portal"]),
			"K": rnd.choice(["Quarterly", "Monthly", "Semi-annual"]),
			"L": rnd.choice(["Referral", "Existing Customer", "Website", "Walk In"]),
		}
		holder = None
		if client_type in ("Individual", "Joint"):
			first, holder = person(cif)
			first["AP"] = "Yes"
			tabs[config.INDIVIDUALS].append(first)
			master["C"] = holder
			if client_type == "Joint":
				second, other = person(cif, primary=False)
				tabs[config.INDIVIDUALS].append(second)
				master["C"] = holder = f"{holder} & {other}"
			documents = {"B": "Completed", "D": rnd.choice(["Completed", "Completed", "Pending"]), "F": "Completed"}
		else:
			word = {"Corporate": companies, "Trust": trusts, "Endowment": endowments}[client_type]
			name = f"Dummy {next(word)}"
			legal = {"Corporate": rnd.choice(["W.L.L.", "B.S.C. (c)", "S.P.C."]), "Trust": "Trust", "Endowment": "Foundation"}[client_type]
			contact_first, contact_last = next(names)
			contact = f"Dummy {contact_first} {contact_last}"
			master["C"] = holder = name
			tabs[config.CORPORATES].append({
				"A": cif,
				"B": name,
				"D": legal,
				"E": f"DCR-{cif}",
				"F": "Bahrain",
				"G": d(rnd.randint(1995, 2018), rnd.randint(1, 12), 1),
				"H": d(rnd.randint(2027, 2031), rnd.randint(1, 12), 1),
				"I": rnd.choice(["Trading", "Real estate", "Logistics", "Contracting", "Charitable activities"]),
				"J": f"Dummy Tower {rnd.randint(1, 60)}, Block {rnd.randint(300, 999)}",
				"K": rnd.choice(CITIES["Bahrain"]),
				"L": "Bahrain",
				"M": contact,
				"N": {"Corporate": "Director", "Trust": "Trustee", "Endowment": "Trustee"}[client_type],
				"O": f"+973 3000 {int(cif) % 10000:04d}",
				"P": f"dummy.{contact_first.lower()}.{contact_last.lower()}@example.com",
				"Q": "No",
				"S": "No",
				"U": rnd.choice(["Below USD 1M", "USD 1M–10M", "USD 10M–50M"]),
				"V": "Business profits" if client_type == "Corporate" else "Contributions",
				"W": "Bahrain",
				"Y": rnd.choice(["Active NFE", "Passive NFE"]),
			})
			signatories = [contact] + [f"Dummy {f} {l}" for f, l in (next(names) for _ in range(rnd.randint(0, 2)))]
			authority = "Sole" if len(signatories) == 1 else "Joint"
			for k, signatory in enumerate(signatories):
				first_word, last_word = signatory.split(" ", 2)[1:]
				tabs[config.RELATED_PARTIES].append({
					"A": cif,
					"B": "Authorised Signatory",
					"C": signatory,
					"D": "Bahraini",
					"F": f"9{int(cif) * 10 + k:08d}"[:9],
					"G": d(rnd.randint(2027, 2032), rnd.randint(1, 12), 1),
					"J": authority,
					"K": f"+973 3000 {(int(cif) * 10 + k) % 10000:04d}",
					"L": f"dummy.{first_word.lower()}.{last_word.lower().replace(' ', '.')}@example.com",
				})
			documents = {"L": "Completed", "M": "Completed", "N": rnd.choice(["Completed", "Pending"]),
				"O": "Completed", "Q": rnd.choice(["Completed", "Pending"]), "R": rnd.choice(["Completed", "Missing"])}
		tabs[config.CLIENT_MASTER].append(master)

		bank, swift = rnd.choice(BANKS)
		verified = rnd.random() < 0.7
		bank_row = {
			"A": cif, "B": bank, "C": "Bahrain", "D": holder, "E": dummy_iban(int(cif)), "F": swift,
			"G": "BHD" if int(cif) % 3 == 0 else "USD", "H": "Yes", "I": "Yes" if verified else "No",
		}
		if verified:
			bank_row.update({"J": rnd.choice(["Call-back", "Bank confirmation letter"]),
				"K": d(rnd.randint(2023, 2025), rnd.randint(1, 12), rnd.randint(1, 28)), "L": MANAGER})
		tabs[config.BANKS].append(bank_row)

		tabs[config.KYC].append({"A": cif, "B": rnd.choices(["Low", "Medium", "High"], [60, 32, 8])[0],
			"K": "Completed", "L": "Completed", "M": rnd.choice(["Completed", "Pending"])})
		tabs[config.CHECKLIST].append({"A": cif, **documents, "I": "Completed", "J": "Completed", "K": "Completed",
			"T": f"Dummy/Clients/{cif}"})

		if status == "Closed":
			continue
		for product in rnd.sample(PRODUCTS, rnd.choice([1, 1, 2])):
			name, asset_class = product[0], product[1]
			commitment = rnd.choice([50, 75, 100, 150, 200, 250, 300, 500, 750, 1000, 1500]) * 1000
			start = d(rnd.randint(2023, 2025), rnd.choice([1, 4, 7, 10]), rnd.randint(1, 20))
			sub_status = rnd.choices(["Active", "Partially Exited", "Matured"], [88, 7, 5])[0]
			tabs[config.INVESTMENTS].append({
				"A": cif, "B": name, "C": asset_class, "D": commitment, "F": currency, "G": start,
				"H": "Yes", "N": sub_status,
			})
			if sub_status != "Active":
				continue  # deposits are recorded on Active subscriptions only
			funded = commitment if rnd.random() < 0.6 else commitment * rnd.choice([0.25, 0.5, 0.75])
			paid, when = 0, start
			for part in ([funded] if rnd.random() < 0.5 else [funded / 2, funded / 2]):
				when = when + datetime.timedelta(days=rnd.randint(5, 40))
				ref += 1
				deposits.append([cif, name, when.isoformat(), f"{part:.2f}", f"DUMMY-REF-{ref:04d}"])
				paid += part
	return tabs, deposits


def build(folder: str, seed: int = 2026) -> dict:
	"""Write the demo workbook, users file and transactions file into `folder`."""
	tabs, deposits = rows(seed)
	workbook = Workbook()
	workbook.remove(workbook.active)
	for tab, headers in config.HEADERS.items():
		sheet = workbook.create_sheet(tab)
		sheet.cell(1, 1, f"{tab} (made-up demo data)")
		for column, header in headers.items():
			index = column_index_from_string(column)
			sheet.cell(config.HEADER_ROW, index, header)
			sheet.cell(config.HEADER_ROW + 1, index, "hint")
			sheet.cell(config.HEADER_ROW + 2, index, "example")
		for offset, row in enumerate(tabs.get(tab, [])):
			for column, value in row.items():
				sheet.cell(config.FIRST_DATA_ROW + offset, column_index_from_string(column), value)
	paths = {
		"path": os.path.join(folder, "demo_clients.xlsx"),
		"user_map": os.path.join(folder, "users.csv"),
		"transactions": os.path.join(folder, "transactions.csv"),
	}
	workbook.save(paths["path"])
	with open(paths["user_map"], "w") as f:
		f.write(f"name,user\n{MANAGER},Administrator\n")
	with open(paths["transactions"], "w") as f:
		f.write("\n".join(",".join(r) for r in deposits) + "\n")
	return paths


def make_products():
	currency = get_system_currency()
	for name, asset_class, rate, basis, frequency, status, closing, maturity in PRODUCTS:
		if frappe.db.exists("Investment Product", name):
			continue
		frappe.get_doc({
			"doctype": "Investment Product",
			"product_name": name,
			"issuer": "Dummy Issuer",
			"underlying_asset": f"Dummy {asset_class.lower()} portfolio",
			"asset_class": asset_class,
			"status": status,
			"currency": currency,
			"annual_return_percent": rate,
			"day_count_basis": basis,
			"distribution_frequency": frequency,
			"closing_date": closing,
			"maturity_date": maturity,
		}).insert()


def make_navs(seed: int = 2026):
	"""A made-up month-end NAV for each demo product, January 2025 to last month."""
	import calendar

	rnd = random.Random(seed)
	today = datetime.date.today()
	for name, *_rest in PRODUCTS:
		doc = frappe.get_doc("Investment Product", name)
		if doc.get("nav_history"):
			continue
		nav, year, month = 100.0, 2025, 1
		while (year, month) < (today.year, today.month):
			nav = round(nav * (1 + rnd.uniform(-0.01, 0.018)), 4)
			doc.append("nav_history", {"nav_date": datetime.date(year, month, calendar.monthrange(year, month)[1]), "nav": nav})
			year, month = (year + 1, 1) if month == 12 else (year, month + 1)
		doc.save()


QUARTERS = [
	("Q1 2025", "2025-01-01", "2025-03-31"),
	("Q2 2025", "2025-04-01", "2025-06-30"),
	("Q3 2025", "2025-07-01", "2025-09-30"),
	("Q4 2025", "2025-10-01", "2025-12-31"),
	("Q1 2026", "2026-01-01", "2026-03-31"),
]


def make_distributions():
	"""Quarterly distributions for the quarterly products: past quarters submitted, the latest
	left as drafts so the Review screen has something to show. A quarter with no deposits yet,
	or already generated, is skipped."""
	from ajyad_investment.distributions import (
		TRANSACTION,
		generate_distributions,
		run_filters,
		submit_distributions,
	)

	made = 0
	for name, *_rest, frequency, _status, _closing, _maturity in PRODUCTS:
		if frequency != "Quarterly":
			continue
		for label, start, end in QUARTERS:
			if frappe.db.exists(TRANSACTION, run_filters(name, label, ["<", 2])):
				continue
			try:
				made += len(generate_distributions(name, label, start, end))
			except frappe.ValidationError:
				frappe.clear_messages()
				continue
			if label != QUARTERS[-1][0]:
				submit_distributions(name, label)
	return made


def load(seed: int = 2026):
	"""Create the demo products, import the demo workbook, and generate distributions."""
	if not frappe.conf.get("allow_tests"):
		frappe.throw("Demo data is for development sites only (set allow_tests on the site).")
	from ajyad_investment.importer import run

	frappe.local.lang = frappe.local.lang or "en"
	make_products()
	with tempfile.TemporaryDirectory() as folder:
		result = run(**build(folder, seed), dry_run=False)
	distributions = make_distributions()
	make_navs(seed)
	return {"counts": result["counts"], "warnings": result["warnings"], "distributions": distributions}
