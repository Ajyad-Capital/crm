# Copyright (c) 2026, Ajyad Capital

import re

import frappe
from frappe import _
from frappe.model.document import Document

# 4-letter bank code, 2-letter country code, 2-character location, optional 3-character branch
SWIFT_PATTERN = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def normalize_swift(value: str | None) -> str:
	return re.sub(r"\s+", "", value or "").upper()


def is_valid_swift(value: str | None) -> bool:
	return bool(SWIFT_PATTERN.match(normalize_swift(value)))


class ClientBank(Document):
	def before_insert(self):
		# Runs before naming, so the record is named by the cleaned code.
		self.swift_code = normalize_swift(self.swift_code)

	def validate(self):
		self.swift_code = normalize_swift(self.swift_code)
		self.bank_name = (self.bank_name or "").strip()
		if not is_valid_swift(self.swift_code):
			frappe.throw(
				_("SWIFT code must be 8 or 11 characters: bank, country, location and optional branch."),
				title=_("Invalid SWIFT Code"),
			)
