"""Everything about the workbook that may need changing, in one place (spec 9).

HEADERS are the expected row-4 header texts, written from the spec because the real workbook
must not be opened here. A dry run on the real file lists every column whose header differs and
shows the header found; correct the text here, or pass a JSON file of corrections as `headers`.
Headers are compared ignoring case, spaces and punctuation.
"""

HEADER_ROW = 4
FIRST_DATA_ROW = 7  # row 5 holds hints, row 6 an example

CLIENT_MASTER = "Client Master"
INDIVIDUALS = "Individual Details"
CORPORATES = "Corporate Details"
RELATED_PARTIES = "Related Parties"
BANKS = "Bank Details"
KYC = "KYC & Compliance"
INVESTMENTS = "Investments"
CHECKLIST = "Document Checklist"

HEADERS = {
	CLIENT_MASTER: {
		"A": "CIF",
		"B": "Client Type",
		"C": "Client Name",
		"D": "Relationship Manager",
		"E": "Client Services Officer",
		"F": "Status",
		"G": "Client Since",
		"H": "Investor Account Number",
		"I": "Preferred Contact Method",
		"J": "Communication Preference",
		"K": "Statement Frequency",
		"L": "Source",
		"M": "Remarks",
	},
	INDIVIDUALS: {
		"A": "Client Reference",
		"B": "Salutation",
		"C": "First Name",
		"D": "Middle Name",
		"E": "Last Name",
		"F": "Full Legal Name",
		"G": "Gender",
		"H": "Date of Birth",
		"I": "Place of Birth",
		"J": "Nationality",
		"K": "Second Nationality",
		"L": "National ID Number",
		"M": "National ID Expiry",
		"O": "Passport Number",
		"P": "Passport Issuing Country",
		"Q": "Passport Expiry",
		"R": "Country Code",
		"S": "Mobile",
		"T": "Phone 2",
		"U": "Phone 3",
		"V": "Email",
		"W": "Email 2",
		"X": "Email 3",
		"Y": "Address",
		"Z": "City",
		"AA": "Country",
		"AB": "Mailing Address",
		"AC": "Employment Status",
		"AD": "Employer",
		"AE": "Occupation",
		"AF": "Annual Income Range",
		"AG": "Net Worth Range",
		"AH": "Source of Wealth",
		"AI": "Source of Funds",
		"AJ": "Tax Residency Country",
		"AK": "Tax ID",
		"AL": "US Person",
		"AM": "PEP",
		"AN": "PEP Details",
		"AO": "Investor Classification",
		"AP": "Investing on Own Behalf",
		"AQ": "UBO",
	},
	CORPORATES: {
		"A": "Client Reference",
		"B": "Organization Name",
		"C": "Trading Name",
		"D": "Legal Form",
		"E": "CR Number",
		"F": "Country of Incorporation",
		"G": "Date of Incorporation",
		"H": "CR Expiry",
		"I": "Business Activity",
		"J": "Address",
		"K": "City",
		"L": "Country",
		"M": "Primary Contact Name",
		"N": "Primary Contact Position",
		"O": "Primary Contact Mobile",
		"P": "Primary Contact Email",
		"Q": "Regulated",
		"R": "Regulator",
		"S": "Listed",
		"T": "Stock Exchange",
		"U": "Annual Revenue Range",
		"V": "Source of Funds",
		"W": "Tax Residency Country",
		"X": "Tax ID",
		"Y": "FATCA / CRS Classification",
	},
	RELATED_PARTIES: {
		"A": "Client",
		"B": "Role",
		"C": "Full Legal Name",
		"D": "Nationality",
		"E": "Date of Birth",
		"F": "ID Number",
		"G": "ID Expiry",
		"H": "Ownership %",
		"I": "PEP",
		"J": "Signing Authority",
		"K": "Mobile",
		"L": "Email",
	},
	BANKS: {
		"A": "Client",
		"B": "Bank Name",
		"C": "Bank Country",
		"D": "Account Holder Name",
		"E": "IBAN",
		"F": "SWIFT",
		"G": "Currency",
		"H": "Primary",
		"I": "Verified",
		"J": "Verification Method",
		"K": "Verification Date",
		"L": "Verified By",
	},
	KYC: {
		"A": "Client",
		"B": "Risk Rating",
		"K": "Investor Questionnaire",
		"L": "FATCA / CRS Form",
		"M": "Client Declaration and Data Consent",
	},
	INVESTMENTS: {
		"A": "Client",
		"B": "Product",
		"C": "Asset Class",
		"D": "Commitment Amount",
		"E": "Units",
		"F": "Currency",
		"G": "Subscription Date",
		"H": "Agreement Signed",
		"N": "Status",
		"O": "Maturity / Exit Date",
		"P": "Remarks",
	},
	CHECKLIST: {
		"A": "Client",
		"B": "Passport",
		"C": "National ID",
		"D": "Proof of Address",
		"E": "Bank Letter",
		"F": "Source of Wealth Evidence",
		"G": "Passport Expiry",
		"H": "National ID Expiry",
		"I": "FATCA / CRS Form",
		"J": "Investor Questionnaire",
		"K": "Subscription Agreement",
		"L": "CR Certificate",
		"M": "Memorandum and Articles",
		"N": "Board Resolution",
		"O": "Shareholder Register",
		"P": "IDs of Related Parties",
		"Q": "Authorised Signatory List",
		"R": "Audited Financial Statements",
		"S": "CR Expiry",
		"T": "Document Folder",
	},
}

# Columns not imported now (phase 2): only how many cells hold a value is reported.
KYC_PHASE_2_COLUMNS = ["C", "D", "E", "F", "G", "H", "I", "J", "N"]

# Document Checklist column -> document type. "IDs of Related Parties" (P) has no type: counted only.
CHECKLIST_DOCUMENTS = {
	"B": "Passport",
	"C": "National ID (CPR)",
	"D": "Proof of Address",
	"E": "Bank Letter / IBAN Certificate",
	"F": "Source of Wealth Evidence",
	"I": "FATCA / CRS Form",
	"J": "Investor Questionnaire",
	"K": "Subscription Agreement",
	"L": "CR Certificate",
	"M": "Memorandum and Articles",
	"N": "Board Resolution",
	"O": "Shareholder Register / UBO Declaration",
	"Q": "Authorised Signatory List",
	"R": "Audited Financial Statements",
}
CHECKLIST_UNTYPED = ["P"]
# Duplicate expiry dates on the checklist, compared with the other tabs: column -> document type.
CHECKLIST_EXPIRY = {"G": "Passport", "H": "National ID (CPR)", "S": "CR Certificate"}

KYC_DOCUMENTS = {
	"K": "Investor Questionnaire",
	"L": "FATCA / CRS Form",
	"M": "Client Declaration and Data Consent",
}

# Status words in the workbook -> Client Document status. Matched ignoring case and spaces.
DOCUMENT_STATUS = {
	"completed": "Valid",
	"complete": "Valid",
	"received": "Valid",
	"valid": "Valid",
	"yes": "Valid",
	"pending": "Pending",
	"in progress": "Pending",
	"requested": "Pending",
	"missing": "Missing",
	"not received": "Missing",
	"no": "Missing",
	"expired": "Expired",
	"not applicable": "Not Applicable",
}

CLIENT_TYPE = {
	"individual": "Individual",
	"joint": "Joint",
	"corporate": "Corporate",
	"trust": "Trust",
	"endowment": "Endowment",
	"endownment": "Endowment",
}

CLIENT_STATUS = {"active": "Active", "dormant": "Dormant", "suspended": "Suspended", "closed": "Closed"}

# Related Parties column B: combined roles become several role rows.
ROLE_WORDS = {
	"director": "Director",
	"ubo": "UBO",
	"shareholder": "Shareholder",
	"signatory": "Authorised Signatory",
	"authorised signatory": "Authorised Signatory",
	"authorized signatory": "Authorised Signatory",
	"authorised to receive information": "Authorised to Receive Information",
}

# Words used for countries that are not Frappe's country names. Extend as needed.
COUNTRY_ALIASES = {
	"bahraini": "Bahrain",
	"kingdom of bahrain": "Bahrain",
	"saudi": "Saudi Arabia",
	"ksa": "Saudi Arabia",
	"uae": "United Arab Emirates",
	"emirati": "United Arab Emirates",
	"kuwaiti": "Kuwait",
	"omani": "Oman",
	"qatari": "Qatar",
	"indian": "India",
	"pakistani": "Pakistan",
	"british": "United Kingdom",
	"uk": "United Kingdom",
	"usa": "United States",
	"us": "United States",
	"american": "United States",
}

BLANK_WORDS = {"n/a", "na", "-", "--", "none", "nil"}
