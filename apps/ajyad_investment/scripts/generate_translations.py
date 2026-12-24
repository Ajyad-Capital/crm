"""Generate the English translations that show Leads as Prospects and Deals as Clients (spec 7).

Collects every user-facing string in the CRM app (frontend __('...') and server _("...")) that
mentions a lead or deal, and writes fixtures/translation.json. Rerun after a CRM upgrade:

    python3 apps/ajyad_investment/scripts/generate_translations.py
"""

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "apps/ajyad_investment/ajyad_investment/fixtures/translation.json"

WORD = re.compile(r"\b(Leads|Lead|leads|lead|LEADS|LEAD|Deals|Deal|deals|deal|DEALS|DEAL)\b")
REPLACE = {
	"Leads": "Prospects", "Lead": "Prospect", "leads": "prospects", "lead": "prospect",
	"LEADS": "PROSPECTS", "LEAD": "PROSPECT",
	"Deals": "Clients", "Deal": "Client", "deals": "clients", "deal": "client",
	"DEALS": "CLIENTS", "DEAL": "CLIENT",
}  # fmt: skip
# Whole strings with a better wording than the word swap.
OVERRIDES = {
	"Deal Owner": "Relationship Manager",
	"Deal owner": "Relationship manager",
	"CRM Lead": "Prospect",
	"CRM Deal": "Client",
	"CRM Leads": "Prospects",
	"CRM Deals": "Clients",
	"Convert to Deal": "Convert to Client",
	"Convert to deal": "Convert to client",
}

PATTERNS = {
	".vue": [re.compile(r"__\(\s*'((?:[^'\\]|\\.)*)'"), re.compile(r'__\(\s*"((?:[^"\\]|\\.)*)"')],
	".js": [re.compile(r"__\(\s*'((?:[^'\\]|\\.)*)'"), re.compile(r'__\(\s*"((?:[^"\\]|\\.)*)"')],
	".py": [re.compile(r'_\(\s*"((?:[^"\\]|\\.)*)"'), re.compile(r"_\(\s*'((?:[^'\\]|\\.)*)'")],
}


def collect() -> set[str]:
	found = set(OVERRIDES)
	for folder in (REPO / "frontend/src", REPO / "crm"):
		for path in folder.rglob("*"):
			if path.suffix not in PATTERNS or "node_modules" in path.parts or "tests" in path.parts:
				continue
			text = path.read_text(errors="ignore")
			for pattern in PATTERNS[path.suffix]:
				for source in pattern.findall(text):
					if "\\" not in source and WORD.search(source):
						found.add(source)
	return found


def translate(source: str) -> str:
	return OVERRIDES.get(source) or WORD.sub(lambda m: REPLACE[m.group(0)], source)


def main():
	records = [
		{
			"doctype": "Translation",
			"name": "ajyad-en-" + hashlib.sha1(source.encode()).hexdigest()[:12],
			"language": "en",
			"source_text": source,
			"translated_text": translate(source),
		}
		for source in sorted(collect())
	]
	OUT.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n")
	print(f"{len(records)} translations written to {OUT.relative_to(REPO)}")


if __name__ == "__main__":
	main()
