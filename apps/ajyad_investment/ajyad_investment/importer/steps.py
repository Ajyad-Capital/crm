"""The import steps (spec 9), in order: banks, products, contacts, organizations, clients, bank
accounts, related parties, documents, subscriptions, transactions.

Each record is saved inside its own savepoint, so one bad record is reported and the import goes
on checking the rest; the caller then rolls everything back if anything failed. Records are
matched by CIF, IBAN, document number or the keys noted on each step, so a second run updates
instead of duplicating.
"""

import csv
import itertools
import re
from dataclasses import dataclass, field

import frappe
from frappe.utils import cint, getdate, today, validate_email_address

from ajyad_investment.client_rules import COMPANY_TYPES, PERSON_TYPES
from ajyad_investment.iban import normalize_iban
from ajyad_investment.importer import config
from ajyad_investment.importer.workbook import (
	as_check,
	as_choice,
	as_date,
	as_number,
	as_text,
	norm,
	redact,
)
from ajyad_investment.related_parties import client_minimum_problems

DEAL = "CRM Deal"
ORG = "CRM Organization"
DOC = "Client Document"
TX_FILE = "transactions.csv"
TX_HEADERS = ["cif", "product", "credit_date", "amount", "bank_reference"]

# Columns whose values identify people; removed from every error message, not only their row's.
SENSITIVE_COLUMNS = {
	config.CLIENT_MASTER: "ACH",
	config.INDIVIDUALS: ["A", "C", "D", "E", "F", "I", "L", "O", "S", "T", "U", "V", "W", "X", "Y", "AB", "AD", "AK", "AN", "AQ"],
	config.CORPORATES: ["A", "B", "C", "E", "J", "M", "O", "P", "X"],
	config.RELATED_PARTIES: ["A", "C", "F", "K", "L"],
	config.BANKS: ["A", "D", "E"],
	config.KYC: ["A"],
	config.INVESTMENTS: ["A"],
	config.CHECKLIST: ["A", "T"],
}


def field_options(doctype, fieldname):
	return (frappe.get_meta(doctype).get_field(fieldname).options or "").split("\n")


@dataclass
class Client:
	row: object
	cif: str
	client_type: str
	client_name: str | None
	values: dict
	people: list = field(default_factory=list)  # contact names, primary first
	organization: str | None = None
	deal: str | None = None
	details: dict = field(default_factory=dict)  # client fields from the other tabs


class Guard:
	"""Run one record's work in a savepoint; on failure roll it back and report it without values."""

	counter = itertools.count()

	def __init__(self, importer, tab, row_number, column=None, row_values=()):
		self.importer = importer
		self.tab = tab
		self.row_number = row_number
		self.column = column
		self.row_values = row_values
		self.ok = True

	def __enter__(self):
		self.savepoint = f"ajyad_import_{next(self.counter)}"
		frappe.db.savepoint(self.savepoint)
		frappe.clear_messages()
		return self

	def __exit__(self, exc_type, exc, tb):
		if exc is None:
			return False
		self.ok = False
		frappe.db.rollback(save_point=self.savepoint)
		message = str(exc) or " ".join(m.get("message", "") if isinstance(m, dict) else str(m) for m in frappe.get_message_log())
		values = [*self.row_values, *self.importer.sensitive]
		self.importer.report.error(
			self.tab, self.row_number, self.column, f"{type(exc).__name__}: {redact(message, values) or 'failed'}"
		)
		frappe.clear_messages()
		return True


class Importer:
	def __init__(self, sheets, report, user_map, transactions_path=None):
		self.sheets = sheets
		self.report = report
		self.user_map = user_map
		self.transactions_path = transactions_path
		self.clients: dict[str, Client] = {}
		self.by_name: dict[str, list[Client]] = {}
		self.countries = {norm(c): c for c in frappe.get_all("Country", pluck="name")}
		self.currencies = {norm(c): c for c in frappe.get_all("Currency", pluck="name")}
		self.sensitive = self._sensitive_values()

	# ---- helpers -------------------------------------------------------------------------

	def _sensitive_values(self):
		values = set()
		for tab, columns in SENSITIVE_COLUMNS.items():
			sheet = self.sheets.get(tab)
			for row in sheet.rows() if sheet else []:
				for column in columns:
					value = row.raw(column)
					if value not in (None, ""):
						values.add(value)
		return values

	def guard(self, row, column=None):
		return Guard(self, row.tab, row.number, column, row.values())

	def country(self, row, column):
		text = row.get(column)
		if not text:
			return None
		name = self.countries.get(norm(text)) or config.COUNTRY_ALIASES.get(norm(text))
		if not name:
			row.error(column, "is not a known country (add it to COUNTRY_ALIASES if it is another spelling)")
		return name

	def currency(self, row, column):
		text = row.get(column)
		if text and norm(text) not in self.currencies:
			row.error(column, "is not a known currency code")
			return None
		return self.currencies.get(norm(text)) if text else None

	def user(self, row, column):
		text = row.get(column)
		if not text:
			return None
		user = self.user_map.get(norm(text))
		if not user and frappe.db.exists("User", text):
			user = text
		if not user:
			row.error(column, "is not in the name-to-User mapping file")
		elif not frappe.db.exists("User", user):
			row.error(column, "is mapped to a user that does not exist")
			return None
		return user

	def choice(self, row, column, doctype, fieldname):
		return row.get(column, as_choice, field_options(doctype, fieldname))

	def link_if_exists(self, row, column, doctype):
		text = row.get(column)
		if not text:
			return None
		match = frappe.db.get_value(doctype, {"name": text}) or next(
			(n for n in frappe.get_all(doctype, pluck="name") if norm(n) == norm(text)), None
		)
		if not match:
			row.warn(column, f"is not a known {doctype}; left blank")
		return match

	def email(self, row, column):
		text = row.get(column)
		if text and not validate_email_address(text):
			row.error(column, "is not a valid email address")
			return None
		return text

	def phone(self, row, column, code=None):
		text = row.get(column)
		if not text:
			return None
		digits = re.sub(r"\D", "", text)
		if text.strip().startswith("00"):
			digits = digits[2:]
		code = re.sub(r"\D", "", code or "")
		if len(digits) < 6:
			row.error(column, "is too short to be a phone number")
			return None
		# The number often repeats the country code already: do not add it twice.
		if code and not (text.strip().startswith(("+", "00")) or digits.startswith(code) and len(digits) > len(code) + 6):
			digits = code + digits
		return "+" + digits

	def find_client(self, row, column="A"):
		"""A client reference: the CIF, or else the exact client name, from Client Master."""
		ref = row.get(column)
		if not ref:
			row.error(column, "client reference is blank")
			return None
		client = self.clients.get(ref)
		if not client:
			matches = self.by_name.get(norm(ref), [])
			if len(matches) == 1:
				client = matches[0]
		if not client:
			row.error(column, "matches no client on Client Master (by CIF or client name)")
		return client

	def ready(self, client):
		"""The client's saved record, or None if it failed earlier (that failure is reported)."""
		return client.deal if client else None

	def upsert(self, doctype, filters, values, row, column=None):
		"""Create or update one record, matched by `filters`. Returns its name or None."""
		with self.guard(row, column) as g:
			name = frappe.db.get_value(doctype, filters) if filters else None
			doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)
			doc.update(values)
			doc.save()
			self.report.count(doctype, "updated" if name else "created")
		return doc.name if g.ok else None

	# ---- 1. Client Master (read first: every other tab refers to it) -------------------

	def read_client_master(self):
		sheet = self.sheets[config.CLIENT_MASTER]
		for row in sheet.rows(skip_blank=False):
			if row.is_blank(["A", "B", "C"]):
				break  # the first empty row ends the clients; a tracker follows
			cif = row.get("A")
			if cif and not re.fullmatch(r"\d+", cif):
				row.error("A", "CIF must be digits only")
				continue
			client_type = config.CLIENT_TYPE.get(norm(row.get("B")))
			if not client_type:
				row.error("B", "is not a client type (Individual, Joint, Corporate, Trust, Endowment)")
			status = row.get("F")
			if status and norm(status) not in config.CLIENT_STATUS:
				row.error("F", "is not a client status (Active, Dormant, Suspended, Closed)")
			if not cif:
				row.error("A", "CIF is blank")
				continue
			if cif in self.clients:
				row.error("A", "CIF appears twice on Client Master")
				continue
			values = {
				"deal_owner": self.user(row, "D"),
				"client_services_officer": self.user(row, "E"),
				"status": config.CLIENT_STATUS.get(norm(status), "Active"),
				"client_since": row.get("G", as_date),
				"investor_account_number": row.get("H"),
				"preferred_contact_method": self.choice(row, "I", DEAL, "preferred_contact_method"),
				"communication_preference": self.choice(row, "J", DEAL, "communication_preference"),
				"statement_frequency": self.choice(row, "K", DEAL, "statement_frequency"),
				"source": row.get("L"),
				"client_remarks": row.get("M"),
			}
			client = Client(row, cif, client_type, row.get("C"), values)
			self.clients[cif] = client
			if client.client_name:
				self.by_name.setdefault(norm(client.client_name), []).append(client)

	# ---- 2. Banks ---------------------------------------------------------------------

	def banks(self):
		for row in self.sheets[config.BANKS].rows():
			swift = (row.get("F") or "").replace(" ", "").upper()
			if not swift:
				row.error("F", "SWIFT code is blank")
				continue
			name, country = row.get("B"), self.country(row, "C")
			existing = frappe.db.get_value("Client Bank", swift, ["bank_name", "country"], as_dict=True)
			if existing:
				if norm(existing.bank_name) != norm(name) or (country and existing.country != country):
					row.warn("B", "bank name or country differs from the bank already saved with this SWIFT code; kept the saved one")
				self.report.count("Client Bank", "matched")
				continue
			with self.guard(row, "F"):
				frappe.get_doc({"doctype": "Client Bank", "swift_code": swift, "bank_name": name, "country": country}).insert()
				self.report.count("Client Bank", "created")

	# ---- 3. Products: they must exist already (owner's answer); check they agree --------

	def products(self):
		self.product_names = {norm(p): p for p in frappe.get_all("Investment Product", pluck="name")}
		for row in self.sheets[config.INVESTMENTS].rows():
			product = self.product_names.get(norm(row.get("B")))
			if not product:
				row.error("B", "product not found: create it in Desk before importing")
				continue
			saved = frappe.db.get_value("Investment Product", product, ["asset_class", "currency"], as_dict=True)
			asset_class = row.get("C")
			if asset_class and norm(asset_class) != norm(saved.asset_class):
				row.error("C", "asset class differs from the product's")
			currency = self.currency(row, "F")
			if currency and currency != saved.currency:
				row.error("F", "currency differs from the product's")

	# ---- 4. Contacts (Individual Details) ---------------------------------------------

	def individual_client(self, row):
		if row.get("A"):
			return self.find_client(row)
		# The reference is often blank: match the full legal name to the client name, exactly.
		matches = self.by_name.get(norm(row.get("F")), [])
		if len(matches) != 1:
			row.error("A", "client reference is blank and the full legal name matches " + ("no client" if not matches else "more than one client"))
			return None
		return matches[0]

	def contacts(self):
		rows_by_client = {}
		for row in self.sheets[config.INDIVIDUALS].rows():
			client = self.individual_client(row)
			if not client:
				continue
			if client.client_type not in PERSON_TYPES:
				row.error("A", "this client is a company; people of companies go on Corporate Details or Related Parties")
				continue
			rows_by_client.setdefault(client.cif, []).append(row)

		for cif, rows in rows_by_client.items():
			client = self.clients[cif]
			if client.client_type == "Individual" and len(rows) != 1:
				for row in rows[1:]:
					row.error("A", "an Individual client has one person; use Joint for two")
				rows = rows[:1]
			for row in rows:
				contact = self.individual_contact(client, row)
				if contact:
					client.people.append(contact)
			first = rows[0]
			client.details.update(
				{
					"source_of_funds": first.get("AI"),
					"investing_on_own_behalf": self.choice(first, "AP", DEAL, "investing_on_own_behalf"),
					"ubo_name": first.get("AQ"),
					"ubo_row": first,
				}
			)
		for client in self.clients.values():
			if client.client_type in PERSON_TYPES and not client.people and client.cif not in rows_by_client:
				client.row.error("A", "no person for this client on Individual Details")

	def individual_contact(self, client, row):
		legal = row.get("F")
		if not legal:
			row.error("F", "full legal name is blank")
			return None
		first, middle, last = row.get("C"), row.get("D"), row.get("E")
		if not first and not last:
			first = legal  # do not guess a split of the legal name
		values = {
			"first_name": first,
			"middle_name": middle,
			"last_name": last,
			"full_legal_name": legal,
			"salutation": self.link_if_exists(row, "B", "Salutation"),
			"gender": self.link_if_exists(row, "G", "Gender"),
			"date_of_birth": row.get("H", as_date),
			"place_of_birth": row.get("I"),
			"nationality": self.country(row, "J"),
			"second_nationality": self.country(row, "K"),
			"employment_status": self.choice(row, "AC", "Contact", "employment_status"),
			"employer": row.get("AD"),
			"occupation": row.get("AE"),
			"annual_income_range": self.choice(row, "AF", "Contact", "annual_income_range"),
			"net_worth_range": self.choice(row, "AG", "Contact", "net_worth_range"),
			"source_of_wealth": self.choice(row, "AH", "Contact", "source_of_wealth"),
			"us_person": self.choice(row, "AL", "Contact", "us_person"),
			"is_pep": self.choice(row, "AM", "Contact", "is_pep"),
			"pep_details": row.get("AN"),
			"investor_classification": self.choice(row, "AO", "Contact", "investor_classification"),
		}
		code = row.get("R")
		phones = [p for p in (self.phone(row, c, code) for c in ("S", "T", "U")) if p]
		emails = [e for e in (self.email(row, c) for c in ("V", "W", "X")) if e]
		tax = (self.country(row, "AJ"), row.get("AK"))
		documents = [
			("National ID (CPR)", row.get("L"), None, row.get("M", as_date), "L"),
			("Passport", row.get("O"), self.country(row, "P"), row.get("Q", as_date), "O"),
		]
		existing = self.match_person(client, legal, [d[1] for d in documents if d[1]])
		contact = self.save_contact(row, existing, values, phones, emails, tax)
		if contact:
			self.address(row, "Contact", contact, row.get("Y"), row.get("Z"), self.country(row, "AA"), "Personal", ("Y", "Z", "AA"))
			if row.get("AB"):
				self.mailing_address(row, contact)
			for doc_type, number, country, expiry, column in documents:
				if number:
					self.pending_documents.append((row, column, doc_type, number, country, expiry, {"contact": contact}))
		return contact

	def match_person(self, client, legal, numbers, organization=None):
		"""An existing contact: by ID document number, else by legal name on the same client or organization."""
		for number in numbers:
			contact = frappe.db.get_value(DOC, {"document_number": number, "contact": ["is", "set"]}, "contact")
			if contact:
				return contact
		candidates = []
		deal = frappe.db.get_value(DEAL, {"cif": client.cif}) if client else None
		if deal:
			candidates += frappe.get_all("CRM Contacts", filters={"parenttype": DEAL, "parent": deal}, pluck="contact")
			candidates += frappe.get_all("Related Party", filters={"client": deal}, pluck="contact")
		if organization:
			candidates += frappe.get_all(
				"Organization Contact", filters={"parenttype": ORG, "parent": organization}, pluck="contact"
			)
		for contact in candidates:
			names = frappe.db.get_value("Contact", contact, ["full_legal_name", "full_name"])
			if names and norm(legal) in (norm(names[0]), norm(names[1])):
				return contact
		return None

	def save_contact(self, row, existing, values, phones=(), emails=(), tax=(None, None)):
		with self.guard(row) as g:
			doc = frappe.get_doc("Contact", existing) if existing else frappe.new_doc("Contact")
			doc.update({k: v for k, v in values.items() if v not in (None, "")})
			known_phones = {re.sub(r"\D", "", p.phone or "") for p in doc.phone_nos}
			for phone in phones:
				if re.sub(r"\D", "", phone) not in known_phones:
					first = not doc.phone_nos
					doc.append("phone_nos", {"phone": phone, "is_primary_mobile_no": int(first), "is_primary_phone": int(first)})
			known_emails = {norm(e.email_id) for e in doc.email_ids}
			for email in emails:
				if norm(email) not in known_emails:
					doc.append("email_ids", {"email_id": email, "is_primary": int(not doc.email_ids)})
			country, tax_id = tax
			if country and not any(t.country == country for t in doc.get("tax_residencies") or []):
				doc.append("tax_residencies", {"country": country, "tax_id": tax_id})
			doc.save()
			self.report.count("Contact", "updated" if existing else "created")
		return doc.name if g.ok else None

	def address(self, row, link_doctype, link_name, line, city, country, address_type, columns):
		if not line and not city and not country:
			return None
		if not line:
			row.error(columns[0], "address has a city or country but no address line")
			return None
		if not city or not country:
			row.error(columns[1] if not city else columns[2], "an address needs a city and a country")
			return None
		with self.guard(row, columns[0]) as g:
			linked = frappe.get_all(
				"Dynamic Link",
				filters={"parenttype": "Address", "link_doctype": link_doctype, "link_name": link_name},
				pluck="parent",
			)
			name = next(
				(a for a in linked if norm(frappe.db.get_value("Address", a, "address_line1")) == norm(line)), None
			)
			doc = frappe.get_doc("Address", name) if name else frappe.new_doc("Address")
			doc.update({"address_title": link_name, "address_type": address_type, "address_line1": line, "city": city, "country": country})
			if not name:
				doc.append("links", {"link_doctype": link_doctype, "link_name": link_name})
			doc.save()
			if address_type in ("Personal", "Office") and not frappe.db.get_value(link_doctype, link_name, "address"):
				frappe.db.set_value(link_doctype, link_name, "address", doc.name)
			self.report.count("Address", "updated" if name else "created")
		return doc.name if g.ok else None

	def mailing_address(self, row, contact):
		# One cell only (owner's answer): reuse the home address's city and country, and warn.
		city, country = row.get("Z"), self.country(row, "AA")
		if not city or not country:
			row.error("AB", "mailing address needs the home address's city and country, which are blank")
			return
		if norm(row.get("AB")) == norm(row.get("Y")):
			return
		if self.address(row, "Contact", contact, row.get("AB"), city, country, "Postal", ("AB", "Z", "AA")):
			row.warn("AB", "mailing address saved with the home address's city and country; check them")

	# ---- 5. Organizations (Corporate Details) -----------------------------------------

	def organizations(self):
		seen = set()
		for row in self.sheets[config.CORPORATES].rows():
			client = self.find_client(row)
			if not client:
				continue
			if client.client_type not in COMPANY_TYPES:
				row.error("A", "this client is a person; people go on Individual Details")
				continue
			if client.cif in seen:
				row.error("A", "a company client has one organization row")
				continue
			seen.add(client.cif)
			name = row.get("B")
			if not name:
				row.error("B", "organization name is blank")
				continue
			cr_number = row.get("E")
			existing = (
				frappe.db.get_value(DOC, {"document_number": cr_number, "organization": ["is", "set"]}, "organization")
				if cr_number
				else None
			) or frappe.db.get_value(ORG, {"organization_name": name})
			values = {
				"organization_name": name,
				"trading_name": row.get("C"),
				"legal_form": self.choice(row, "D", ORG, "legal_form"),
				"country_of_incorporation": self.country(row, "F"),
				"date_of_incorporation": row.get("G", as_date),
				"business_activity": row.get("I"),
				"is_regulated": self.choice(row, "Q", ORG, "is_regulated"),
				"regulator": row.get("R"),
				"is_listed": self.choice(row, "S", ORG, "is_listed"),
				"stock_exchange": row.get("T"),
				"annual_revenue_range": self.choice(row, "U", ORG, "annual_revenue_range"),
				"fatca_crs_classification": self.choice(row, "Y", ORG, "fatca_crs_classification"),
			}
			tax = (self.country(row, "W"), row.get("X"))
			with self.guard(row, "B") as g:
				doc = frappe.get_doc(ORG, existing) if existing else frappe.new_doc(ORG)
				doc.update({k: v for k, v in values.items() if v not in (None, "")})
				if tax[0] and not any(t.country == tax[0] for t in doc.get("tax_residencies") or []):
					doc.append("tax_residencies", {"country": tax[0], "tax_id": tax[1]})
				doc.save()
				self.report.count(ORG, "updated" if existing else "created")
			if not g.ok:
				continue
			client.organization = doc.name
			client.details["source_of_funds"] = row.get("V")
			self.address(row, ORG, doc.name, row.get("J"), row.get("K"), self.country(row, "L"), "Office", ("J", "K", "L"))
			if cr_number:
				self.pending_documents.append((row, "E", "CR Certificate", cr_number, None, row.get("H", as_date), {"organization": doc.name}))
			self.primary_contact(row, client, doc.name)
		for client in self.clients.values():
			if client.client_type in COMPANY_TYPES and client.cif not in seen:
				client.row.error("A", "no organization for this company client on Corporate Details")

	def primary_contact(self, row, client, organization):
		name = row.get("M")
		if not name:
			return
		existing = self.match_person(client, name, [], organization)
		contact = self.save_contact(
			row,
			existing,
			{"first_name": name, "full_legal_name": name},
			[p for p in [self.phone(row, "O")] if p],
			[e for e in [self.email(row, "P")] if e],
		)
		if contact:
			self.link_to_organization(row, organization, contact, position=row.get("N"), primary=True)

	def link_to_organization(self, row, organization, contact, position=None, primary=False):
		with self.guard(row):
			org = frappe.get_doc(ORG, organization)
			existing = next((r for r in org.linked_contacts if r.contact == contact), None)
			if existing:
				if position:
					existing.position = position
			else:
				if primary:
					for r in org.linked_contacts:
						r.is_primary = 0
				org.append(
					"linked_contacts",
					{"contact": contact, "position": position, "is_primary": int(primary or not org.linked_contacts)},
				)
			org.save()

	# ---- 6. Clients -------------------------------------------------------------------

	def clients_step(self):
		kyc = {}
		for row in self.sheets[config.KYC].rows():
			client = self.find_client(row)
			if client:
				kyc[client.cif] = self.choice(row, "B", DEAL, "risk_rating")
		folders = {}
		for row in self.sheets[config.CHECKLIST].rows():
			client = self.find_client(row)
			if client and row.get("T"):
				folders[client.cif] = row.get("T")

		for client in self.clients.values():
			row = client.row
			if not client.client_type:
				continue
			if client.client_type in PERSON_TYPES and not client.people:
				continue
			if client.client_type in COMPANY_TYPES and not client.organization:
				continue
			values = {k: v for k, v in client.values.items() if v not in (None, "")}
			values.update(
				{
					"client_type": client.client_type,
					"cif": client.cif,
					"organization": client.organization,
					"source_of_funds": client.details.get("source_of_funds"),
					"investing_on_own_behalf": client.details.get("investing_on_own_behalf"),
					"risk_rating": kyc.get(client.cif),
					"document_folder": folders.get(client.cif),
				}
			)
			values = {k: v for k, v in values.items() if v not in (None, "")}
			source = values.pop("source", None)
			if source:
				values["source"] = self.lead_source(row, source)
			if client.client_type == "Joint" and client.client_name:
				values["client_name"] = client.client_name
			with self.guard(row) as g:
				name = frappe.db.get_value(DEAL, {"cif": client.cif})
				doc = frappe.get_doc(DEAL, name) if name else frappe.new_doc(DEAL)
				doc.update(values)
				present = {r.contact for r in doc.contacts}
				for i, contact in enumerate(client.people):
					if contact not in present:
						doc.append("contacts", {"contact": contact, "is_primary": int(i == 0 and not doc.contacts)})
				doc.save()
				self.report.count(DEAL, "updated" if name else "created")
			if g.ok:
				client.deal = doc.name
				if client.client_name and client.client_type != "Joint" and norm(doc.client_name) != norm(client.client_name):
					row.warn("C", "client name on Client Master differs from the name taken from the contact or organization")

	def lead_source(self, row, source):
		existing = next((s for s in frappe.get_all("CRM Lead Source", pluck="name") if norm(s) == norm(source)), None)
		if existing:
			return existing
		with self.guard(row, "L") as g:
			doc = frappe.get_doc({"doctype": "CRM Lead Source", "source_name": source}).insert()
			row.warn("L", "new source added to the source list")
		return doc.name if g.ok else None

	# ---- 7. Bank accounts -------------------------------------------------------------

	def bank_accounts(self):
		rows_by_client = {}
		for row in self.sheets[config.BANKS].rows():
			client = self.find_client(row)
			if self.ready(client):
				rows_by_client.setdefault(client.cif, []).append(row)
		for cif, rows in rows_by_client.items():
			client = self.clients[cif]
			deal = frappe.get_doc(DEAL, client.deal)
			for row in rows:
				holder = row.get("D")
				if holder and norm(holder) != norm(deal.client_name):
					row.warn("D", "account holder name differs from the client name")
				iban = normalize_iban(row.get("E"))
				if not iban:
					row.error("E", "IBAN is blank")
					continue
				values = {
					"bank": (row.get("F") or "").replace(" ", "").upper(),
					"iban": iban,
					"currency": self.currency(row, "G"),
					"is_primary": row.get("H", as_check),
					"is_verified": row.get("I", as_check),
					"verification_method": self.choice(row, "J", "Client Bank Account", "verification_method"),
					"verification_date": row.get("K", as_date),
					"verified_by": self.user(row, "L"),
				}
				with self.guard(row, "E") as g:
					deal = frappe.get_doc(DEAL, client.deal)
					existing = next((r for r in deal.bank_accounts if normalize_iban(r.iban) == iban), None)
					if existing:
						existing.update(values)
					else:
						deal.append("bank_accounts", values)
					deal.save()
					self.report.count("Client Bank Account", "updated" if existing else "created")
				if g.ok:
					# Bank warnings (IBAN country, verification); client warnings are reported later.
					for message in frappe.get_message_log():
						text = message.get("message") if isinstance(message, dict) else str(message)
						if "related party" not in text.lower():
							row.warn("E", redact(text, [*row.values(), *self.sensitive]))

	# ---- 8. Related parties -----------------------------------------------------------

	def related_parties(self):
		for row in self.sheets[config.RELATED_PARTIES].rows():
			client = self.find_client(row)
			if not self.ready(client):
				continue
			name = row.get("C")
			if not name:
				row.warn("C", "no person named; row skipped")
				continue
			roles = self.roles(row)
			if roles is None:
				continue
			number = row.get("F")
			contact = self.match_person(client, name, [number] if number else [], client.organization)
			contact = self.save_contact(
				row,
				contact,
				{
					"first_name": name,
					"full_legal_name": name,
					"nationality": self.country(row, "D"),
					"date_of_birth": row.get("E", as_date),
					"is_pep": self.choice(row, "I", "Contact", "is_pep"),
				},
				[p for p in [self.phone(row, "K")] if p],
				[e for e in [self.email(row, "L")] if e],
			)
			if not contact:
				continue
			if client.organization:
				self.link_to_organization(row, client.organization, contact)
			ownership = row.get("H", as_number)
			if ownership is not None and 0 < ownership <= 1 and isinstance(row.raw("H"), float):
				ownership *= 100  # a percent-formatted cell holds 0.25 for 25%
			self.save_related_party(
				row,
				client,
				contact,
				roles,
				{"ownership_percent": ownership, "signing_authority": row.get("J", as_choice, ["Sole", "Joint", "N/A"])},
			)
			if number:
				doc_type = "National ID (CPR)" if re.fullmatch(r"\d{9}", number) else "Passport"
				self.pending_documents.append((row, "F", doc_type, number, None, row.get("G", as_date), {"contact": contact}))

		# Individual Details column AQ: the UBO of a person client.
		for client in self.clients.values():
			name, row = client.details.get("ubo_name"), client.details.get("ubo_row")
			if not name or not self.ready(client):
				continue
			contact = self.match_person(client, name, [])
			contact = self.save_contact(row, contact, {"first_name": name, "full_legal_name": name})
			if contact:
				self.save_related_party(row, client, contact, ["UBO"], {}, column="AQ")

		for client in self.clients.values():
			if self.ready(client):
				deal = frappe.get_doc(DEAL, client.deal)
				for problem in client_minimum_problems(deal):
					client.row.warn("A", problem)

	def roles(self, row):
		text = row.get("B")
		if not text:
			row.error("B", "role is blank")
			return None
		roles = []
		for part in re.split(r"\s*(?:&|/|,|\band\b|\+)\s*", text, flags=re.IGNORECASE):
			role = config.ROLE_WORDS.get(norm(part))
			if not role:
				row.error("B", "has a role that is not known (Director, UBO, Shareholder, Signatory, ...)")
				return None
			if role not in roles:
				roles.append(role)
		return roles

	def save_related_party(self, row, client, contact, roles, values, column=None):
		with self.guard(row, column) as g:
			name = frappe.db.get_value("Related Party", {"client": client.deal, "contact": contact})
			doc = frappe.get_doc("Related Party", name) if name else frappe.new_doc("Related Party")
			doc.update({"client": client.deal, "contact": contact})
			doc.update({k: v for k, v in values.items() if v not in (None, "")})
			have = [r.role for r in doc.roles]
			for role in roles:
				if role not in have:
					doc.append("roles", {"role": role})
			doc.save()
			self.report.count("Related Party", "updated" if name else "created")
		return g.ok

	# ---- 9. Documents -----------------------------------------------------------------

	def documents(self):
		today_ = getdate(today())
		for row, column, doc_type, number, country, expiry, link in self.pending_documents:
			status = "Expired" if expiry and expiry < today_ else "Valid"
			self.upsert(
				DOC,
				{"document_type": doc_type, "document_number": number},
				{"document_type": doc_type, "document_number": number, "issuing_country": country, "expiry_date": expiry, "status": status, **link},
				row,
				column,
			)

		for row in self.sheets[config.KYC].rows():
			client = self.find_client(row)
			if not self.ready(client):
				continue
			for column, doc_type in config.KYC_DOCUMENTS.items():
				self.status_document(row, column, doc_type, {"client": client.deal})
			filled = sum(1 for c in config.KYC_PHASE_2_COLUMNS if row.raw(c) not in (None, ""))
			self.kyc_phase_2 += filled

		for row in self.sheets[config.CHECKLIST].rows():
			client = self.find_client(row)
			if not self.ready(client):
				continue
			for column, doc_type in config.CHECKLIST_DOCUMENTS.items():
				if doc_type == "Subscription Agreement":
					continue  # after subscriptions
				applies_to = frappe.db.get_value("Client Document Type", doc_type, "applies_to")
				if applies_to == "Person":
					if client.client_type not in PERSON_TYPES:
						if row.get(column):
							row.warn(column, "person document on a company client; not imported")
						continue
					for contact in client.people:  # both holders of a Joint client (owner's answer)
						self.status_document(row, column, doc_type, {"contact": contact})
				elif applies_to == "Company":
					if not client.organization:
						if row.get(column):
							row.warn(column, "company document on a person client; not imported")
						continue
					self.status_document(row, column, doc_type, {"organization": client.organization})
				else:
					self.status_document(row, column, doc_type, {"client": client.deal})
			for column in config.CHECKLIST_UNTYPED:
				if row.get(column):
					self.untyped_checklist += 1
			for column, doc_type in config.CHECKLIST_EXPIRY.items():
				expiry = row.get(column, as_date)
				if not expiry:
					continue
				owners = [{"contact": c} for c in client.people] + ([{"organization": client.organization}] if client.organization else [])
				saved = [
					getdate(d)
					for owner in owners
					for d in frappe.get_all(DOC, filters={"document_type": doc_type, "expiry_date": ["is", "set"], **owner}, pluck="expiry_date")
				]
				if saved and expiry not in saved:
					row.warn(column, f"expiry date differs from the {doc_type} expiry on the other tabs; the other tab's date was kept")

	def status_document(self, row, column, doc_type, link):
		text = row.get(column)
		if not text:
			return
		status = config.DOCUMENT_STATUS.get(norm(text))
		if not status:
			row.error(column, "is not a known document status (add it to DOCUMENT_STATUS)")
			return
		numbered = frappe.db.get_value(DOC, {"document_type": doc_type, "document_number": ["is", "set"], **link}, "status")
		if numbered:
			if numbered != status:
				row.warn(column, "status differs from the numbered document on another tab; the numbered document was kept")
			return
		self.upsert(
			DOC,
			{"document_type": doc_type, "document_number": ["is", "not set"], **link},
			{"document_type": doc_type, "status": status, **link},
			row,
			column,
		)

	# ---- 10. Subscriptions ------------------------------------------------------------

	def subscriptions(self):
		for row in self.sheets[config.INVESTMENTS].rows():
			client = self.find_client(row)
			product = self.product_names.get(norm(row.get("B")))
			if not self.ready(client) or not product:
				continue
			date = row.get("G", as_date)
			commitment = row.get("D", as_number)
			status = self.choice(row, "N", "Client Subscription", "status")
			if not date:
				row.error("G", "subscription date is blank")
				continue
			values = {
				"client": client.deal,
				"product": product,
				"commitment_amount": commitment,
				"units": row.get("E", as_number),
				"subscription_date": date,
				"agreement_signed": row.get("H", as_check),
				"status": status or "Active",
				"remarks": row.get("P"),
			}
			end = row.get("O", as_date)
			if end and (status or "Active") == "Active":
				maturity = frappe.db.get_value("Investment Product", product, "maturity_date")
				if not maturity or getdate(maturity) != end:
					row.warn("O", "an Active subscription's date is taken as the product's maturity date; confirm it on the product")
			elif end:
				values["exit_date"] = end
			self.upsert(
				"Client Subscription",
				{"client": client.deal, "product": product, "subscription_date": date},
				values,
				row,
			)

		for row in self.sheets[config.CHECKLIST].rows():
			client = self.find_client(row)
			if not self.ready(client):
				continue
			for subscription in frappe.get_all("Client Subscription", filters={"client": client.deal}, pluck="name"):
				self.status_document(row, "K", "Subscription Agreement", {"subscription": subscription})

	# ---- 11. Transactions (transactions.csv) ------------------------------------------

	def transactions(self):
		if not self.transactions_path:
			return
		text = frappe.read_file(self.transactions_path) or ""
		reader = csv.reader(text.splitlines())
		header = [h.strip().lower() for h in next(reader, [])]
		if header[: len(TX_HEADERS)] != TX_HEADERS:
			self.report.error(TX_FILE, 1, None, f"headers must be: {', '.join(TX_HEADERS)}")
			return
		for number, cells in enumerate(reader, start=2):
			if not any(c.strip() for c in cells):
				continue
			cif, product_name, credit_date, amount, reference = (cells + [""] * 5)[:5]
			values = [c for c in cells if c]

			def error(column, message, number=number):
				self.report.error(TX_FILE, number, column, message)

			client = self.clients.get(cif.strip())
			deal = client.deal if client else frappe.db.get_value(DEAL, {"cif": cif.strip()})
			product = self.product_names.get(norm(product_name))
			if not deal:
				error("cif", "matches no client")
				continue
			if not product:
				error("product", "matches no product")
				continue
			try:
				date = as_date(credit_date)
				amount = as_number(amount)
			except ValueError as e:
				error("credit_date or amount", str(e))
				continue
			if not date or not amount:
				error("credit_date or amount", "is blank")
				continue
			subscriptions = frappe.get_all(
				"Client Subscription", filters={"client": deal, "product": product, "status": "Active"}, pluck="name"
			)
			if len(subscriptions) != 1:
				error("product", "the client has " + ("no" if not subscriptions else "more than one") + " Active subscription to this product")
				continue
			filters = {
				"subscription": subscriptions[0],
				"transaction_type": "Funds Added",
				"transaction_date": date,
				"amount": amount,
				"bank_reference": reference.strip() or ["is", "not set"],
				"docstatus": 1,
			}
			if frappe.db.exists("Investment Transaction", filters):
				self.report.count("Investment Transaction", "matched")
				continue
			with Guard(self, TX_FILE, number, None, values):
				doc = frappe.get_doc(
					{
						"doctype": "Investment Transaction",
						"subscription": subscriptions[0],
						"transaction_type": "Funds Added",
						"transaction_date": date,
						"amount": amount,
						"bank_reference": reference.strip() or None,
					}
				).insert()
				doc.submit()
				self.report.count("Investment Transaction", "created")

	# ---- run --------------------------------------------------------------------------

	def run(self):
		self.pending_documents = []
		self.kyc_phase_2 = 0
		self.untyped_checklist = 0
		self.read_client_master()
		self.banks()
		self.products()
		self.contacts()
		self.organizations()
		self.clients_step()
		self.bank_accounts()
		self.related_parties()
		self.documents()
		self.subscriptions()
		self.transactions()
		self.bump_next_cif()
		if self.kyc_phase_2:
			self.report.warn(config.KYC, None, None, f"{self.kyc_phase_2} phase 2 cells hold a value and were not imported")
		if self.untyped_checklist:
			self.report.warn(
				config.CHECKLIST, None, "P", f"{self.untyped_checklist} rows have a status for related parties' IDs; there is no document type for it, not imported"
			)

	def bump_next_cif(self):
		numbers = [cint(c) for c in self.clients]
		if not numbers:
			return
		current = cint(frappe.db.get_single_value("Ajyad CRM Settings", "next_cif"))
		if current <= max(numbers):
			frappe.db.set_single_value("Ajyad CRM Settings", "next_cif", max(numbers) + 1)
			self.report.count("Ajyad CRM Settings", "next CIF moved past the imported CIFs")
