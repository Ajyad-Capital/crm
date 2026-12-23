"""IBAN cleaning and check-digit validation (ISO 13616, mod 97)."""

import re

IBAN_PATTERN = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$")


def normalize_iban(value: str | None) -> str:
	return re.sub(r"\s+", "", value or "").upper()


def is_valid_iban(value: str | None) -> bool:
	iban = normalize_iban(value)
	if not IBAN_PATTERN.match(iban):
		return False
	rearranged = iban[4:] + iban[:4]
	return int("".join(str(int(char, 36)) for char in rearranged)) % 97 == 1


def iban_check_digits(country: str, bban: str) -> str:
	"""Check digits for a country code and BBAN; used to build dummy IBANs in tests."""
	rearranged = bban + country + "00"
	return f"{98 - int(''.join(str(int(char, 36)) for char in rearranged)) % 97:02d}"
