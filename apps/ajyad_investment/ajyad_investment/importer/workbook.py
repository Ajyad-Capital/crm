"""Reading the workbook, cleaning cells, and reporting problems without their values (spec 1, 9)."""

import datetime
import re
from dataclasses import dataclass, field

import frappe
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

from ajyad_investment.importer import config


def norm(text) -> str:
	"""For comparing names and words: lower case, single spaces."""
	return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def header_key(text) -> str:
	return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def clean(value):
	"""Trim text and turn "N/A" and similar into blank."""
	if isinstance(value, str):
		value = re.sub(r"\s+", " ", value).strip()
		if not value or value.lower() in config.BLANK_WORDS:
			return None
	return value


class CellError(ValueError):
	"""A cell that cannot be read. The message never holds the value."""


def as_text(value):
	value = clean(value)
	if value is None:
		return None
	if isinstance(value, float) and value.is_integer():
		value = int(value)
	if isinstance(value, datetime.datetime | datetime.date):
		raise CellError("expected text, found a date")
	return str(value)


def as_date(value):
	value = clean(value)
	if value is None:
		return None
	if isinstance(value, datetime.datetime):
		return value.date()
	if isinstance(value, datetime.date):
		return value
	text = str(value)
	for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y"):
		try:
			return datetime.datetime.strptime(text, fmt).date()
		except ValueError:
			continue
	raise CellError("is not a date (use a date cell, or day/month/year)")


def as_number(value):
	value = clean(value)
	if value is None:
		return None
	if isinstance(value, bool):
		raise CellError("is not a number")
	if isinstance(value, int | float):
		return float(value)
	try:
		return float(str(value).replace(",", ""))
	except ValueError:
		raise CellError("is not a number") from None


def as_check(value):
	value = clean(value)
	if value is None:
		return 0
	if isinstance(value, bool):
		return int(value)
	if isinstance(value, int | float):
		return int(bool(value))
	word = norm(value)
	if word in ("yes", "y", "true", "1", "x", "✓", "signed", "verified"):
		return 1
	if word in ("no", "n", "false", "0"):
		return 0
	raise CellError("must be Yes or No")


def as_choice(value, options):
	"""Match a Select option ignoring case and spaces."""
	text = as_text(value)
	if text is None:
		return None
	for option in options:
		if option and norm(option) == norm(text):
			return option
	raise CellError("is not one of the allowed options")


@dataclass
class Problem:
	tab: str
	row: int | None
	column: str | None
	message: str

	def __str__(self):
		where = [f"tab '{self.tab}'"]
		if self.row:
			where.append(f"row {self.row}")
		if self.column:
			header = config.HEADERS.get(self.tab, {}).get(self.column)
			where.append(f"column {self.column}" + (f" ({header})" if header else ""))
		return f"{', '.join(where)}: {self.message}"


@dataclass
class Report:
	errors: list = field(default_factory=list)
	warnings: list = field(default_factory=list)
	counts: dict = field(default_factory=dict)

	def error(self, tab, row, column, message):
		self.errors.append(Problem(tab, row, column, message))

	def warn(self, tab, row, column, message):
		self.warnings.append(Problem(tab, row, column, message))

	def count(self, doctype, action):
		key = f"{doctype}: {action}"
		self.counts[key] = self.counts.get(key, 0) + 1

	def as_dict(self):
		return {
			"errors": [str(p) for p in self.errors],
			"warnings": [str(p) for p in self.warnings],
			"counts": dict(sorted(self.counts.items())),
		}


def redact(message: str, values) -> str:
	"""Remove every cell value of the row from an error message, longest first."""
	message = re.sub(r"<[^>]+>", "", str(message or ""))
	texts = sorted({str(v).strip() for v in values if v not in (None, "") and len(str(v).strip()) > 2}, key=len, reverse=True)
	for text in texts:
		# Whole words only, so a short cell such as "No" does not cut words like "not".
		pattern = (r"\b" if text[0].isalnum() else "") + re.escape(text) + (r"\b" if text[-1].isalnum() else "")
		message = re.sub(pattern, "[value]", message, flags=re.IGNORECASE)
	return message


class Row:
	"""One data row. Read cells with the typed getters; problems name the column, not the value."""

	def __init__(self, sheet, number, cells):
		self.sheet = sheet
		self.number = number
		self.cells = cells

	@property
	def tab(self):
		return self.sheet.name

	def raw(self, column):
		index = column_index_from_string(column) - 1
		return self.cells[index] if index < len(self.cells) else None

	def values(self):
		return [c for c in self.cells if c not in (None, "")]

	def get(self, column, reader=as_text, *args):
		try:
			return reader(self.raw(column), *args)
		except CellError as e:
			self.sheet.report.error(self.tab, self.number, column, str(e))
			return None

	def is_blank(self, columns=None):
		columns = columns or list(config.HEADERS[self.tab])
		return all(clean(self.raw(c)) is None for c in columns)

	def error(self, column, message):
		self.sheet.report.error(self.tab, self.number, column, message)

	def warn(self, column, message):
		self.sheet.report.warn(self.tab, self.number, column, message)


class Sheet:
	def __init__(self, name, worksheet, report, headers):
		self.name = name
		self.report = report
		self.headers = headers
		self.rows_ = [list(r) for r in worksheet.iter_rows(values_only=True)]

	def check_headers(self) -> bool:
		found = self.rows_[config.HEADER_ROW - 1] if len(self.rows_) >= config.HEADER_ROW else []
		ok = True
		for column, expected in self.headers.items():
			index = column_index_from_string(column) - 1
			actual = found[index] if index < len(found) else None
			if header_key(actual) != header_key(expected):
				# Header text is not client data, so the header found is shown to help fix HEADERS.
				shown = str(actual).strip() if actual not in (None, "") else "(empty)"
				self.report.error(self.name, config.HEADER_ROW, column, f"header should be '{expected}', found '{shown}'")
				ok = False
		return ok

	def rows(self, skip_blank=True):
		for number, cells in enumerate(self.rows_[config.FIRST_DATA_ROW - 1 :], start=config.FIRST_DATA_ROW):
			row = Row(self, number, cells)
			if not skip_blank or not row.is_blank():
				yield row


def open_workbook(path, report, header_overrides=None):
	"""All eight tabs, with headers checked. Returns None if a tab is missing or a header differs."""
	workbook = load_workbook(path, read_only=True, data_only=True)
	sheets = {}
	for name, headers in config.HEADERS.items():
		headers = {**headers, **(header_overrides or {}).get(name, {})}
		if name not in workbook.sheetnames:
			report.error(name, None, None, "tab not found")
			continue
		sheet = Sheet(name, workbook[name], report, headers)
		sheet.check_headers()
		sheets[name] = sheet
	workbook.close()
	return None if report.errors else sheets


def read_user_map(path):
	"""The owner's name-to-User file: a CSV with columns name,user (or a JSON object)."""
	if not path:
		return {}
	text = frappe.read_file(path) or ""
	if path.endswith(".json"):
		return {norm(k): v for k, v in frappe.parse_json(text).items()}
	mapping = {}
	for line in text.splitlines()[1:]:
		if line.strip():
			name, _, user = line.rpartition(",")
			mapping[norm(name.strip('"'))] = user.strip().strip('"')
	return mapping
