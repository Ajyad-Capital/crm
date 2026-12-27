# Investment Team CRM: build specification

Build a custom Frappe app, `ajyad_investment`, on top of Frappe CRM for the investment team at Ajyad Capital (Bahrain).
This file is the source of truth. It follows the "At a glance" diagram in the owner's doc "Client data model for Frappe CRM". The field tables lower in that doc, and the earlier `ajyad_investment_doctypes.zip`, show an older design. Do not use them.

The owner's answers after phase 0 are applied below. The real field names in the installed code, and how the conversion function behaves, are in [phase-0-report.md](phase-0-report.md). Where the two differ, the report wins.

Tags used below:

- **[DECIDED]** the owner asked for this.
- **[ASSUMED]** a recommendation the owner has not confirmed yet. Build it this way, but keep it easy to change. All are listed in section 12.
- **[VERIFIED]** was marked [VERIFY]; checked against the installed code in phase 0. See the phase 0 report.

---

## 1. Rules for Claude Code

### Data protection (read first)

1. Never open, read, print, summarise or upload the completed client workbook, the signed distribution PDFs, or a database dump. They hold personal data covered by Bahrain's PDPL (Law No. 30 of 2018).
2. Never put real names, ID numbers, IBANs, CIFs, phone numbers or emails in code, tests, fixtures, commits or logs. Use dummy data such as `Dummy Person A`, CIF `90001`.
3. Work on a development site with dummy data only. The owner runs the real import on the company's own server.
4. Import logs may show the tab, row number and field name. They must not show the value.
5. Add to `.gitignore`: `*.xlsx`, `*.xls`, `*.csv`, `*.pdf`, `*.sql`, `*.sql.gz`, `private/`, `import_data/`. Allow only `tests/dummy/*`.
6. Do not send client data to any external service.

### Engineering

1. Do not edit the `frappe` or `crm` apps. Use custom fields, property setters, hooks, form scripts and new DocTypes in `ajyad_investment`.
2. The app lives in the CRM fork's repository under `apps/ajyad_investment`. Every change goes on a feature branch off `investments-production`. **[DECIDED]**
3. Before writing code, read these DocTypes in the installed `crm` app and report the exact field names: CRM Lead, CRM Deal, CRM Contacts, CRM Organization, CRM Deal Status, CRM Lead Status, CRM Lead Source, plus the function that converts a lead to a deal. If a name here differs from the code, the code wins. Tell the owner. (Done in phase 0.)
4. Enforce every rule on the server. The frontend only makes it easier to follow.
5. Ship custom fields, property setters and master data as fixtures, so a fresh site can be rebuilt with `install-app` and `migrate`.
6. Write a test for every rule in sections 4 to 7.
7. Work in the phases in section 11. Stop at the end of each phase and show test results.
8. If something is unclear, ask. Do not invent business rules.

---

## 2. Tables

### The eight main tables in the diagram

Names in Frappe stay the same underneath; only labels change.

| Diagram | DocType | New or existing | Holds |
| --- | --- | --- | --- |
| Prospect | CRM Lead | Existing, relabelled **[DECIDED]** | Client type, contacts or organization, status, manager, lead source. No CIF |
| Client | CRM Deal | Existing, relabelled **[DECIDED]** | CIF, client type, contacts or organization, bank details, status, manager, risk |
| Contact | Contact | Existing + custom fields **[DECIDED]** | One per person: personal details, KYC documents |
| Organization | CRM Organization | Existing + custom fields **[DECIDED]** | One per company: company details, linked contacts, KYB documents |
| Related Party | Related Party (child of Client) | New **[DECIDED]** | A contact who signs on behalf of the client, with Sole or Joint authority |
| Product | Investment Product | New **[DECIDED]** | Product terms, e.g. SOWA |
| Client Subscription | Client Subscription | New **[DECIDED]** | Client × product: commitment, units, dates, status |
| Transactions | Investment Transaction | New, submittable **[DECIDED]** | Funds added and distributions |

Investment Product is separate from the CRM's own CRM Product and CRM Products (product lines and totals on a lead or deal). Hide the standard Products tab on Clients and Prospects. **[DECIDED]**

### Supporting tables

These store lines that the diagram shows inside a box. They are not separate modules for the user.

| Diagram line | Stored in |
| --- | --- |
| KYC documents, KYB documents, CR number | Client Document + Client Document Type |
| Bank details | Fields on the Client (one account per client) |
| Linked contacts, on Client and Prospect | CRM Contacts (existing child table) |
| Linked contacts, on Organization | Organization Contact (child) |
| Tax residency | Tax Residency (child of Contact and Organization) |
| Next CIF | Ajyad CRM Settings (Single) |

### How they link

```mermaid
flowchart TD
    Contact -->|individual or joint| Prospect
    Organization -->|corporate| Prospect
    Contact -->|a company's people| Organization
    Prospect -->|converted, gets a CIF| Client
    Contact -->|individual or joint| Client
    Organization -->|corporate| Client
    Contact --> RelatedParty[Related Party]
    Client -->|1 or more| RelatedParty
    Client --> Subscription[Client Subscription]
    Product --> Subscription
    Subscription --> Transactions
```

Principles:

- One Contact per person and one Organization per company, however many CIFs they are linked to.
- Signing authority is stored only on the Client's Related Parties table, never on Organization. **[DECIDED, owner]** Director, shareholder and UBO roles are not recorded.
- Store each fact once. Calculate totals, latest values and completeness.

---

## 3. Fields

`*` = mandatory. Personal and company details are not mandatory in the database, because the source data has gaps. Completeness is checked by the rules in section 4.

### 3.1 Client (CRM Deal)

| Field | Type | Notes |
| --- | --- | --- |
| cif | Data, unique, read only | Set at conversion or import |
| client_type* | Select: Individual, Joint, Corporate, Trust, Endowment | Drives section 4. Not mandatory at database level, so existing deals still save |
| client_name | Data | Filled by rule 4.3. The Deal's title field is `organization`; point it at `client_name` **[VERIFIED]** |
| contacts (standard) **[VERIFIED]** | Table: CRM Contacts | Account owners. Individual and Joint only |
| organization (standard) **[VERIFIED]** | Link CRM Organization | Corporate, Trust and Endowment only |
| lead (standard) **[VERIFIED]** | Link CRM Lead | The Prospect it came from |
| status (standard) | Link CRM Deal Status | Exactly four: Active, Dormant, Suspended, Closed. They replace the default deal statuses **[DECIDED]**. Status types: Active is Open (a new deal takes the first Open status), Dormant and Suspended are On Hold, Closed is Won (moving to Won records closed_date); none is Lost, which would demand a lost reason **[ASSUMED]** |
| deal_owner (standard) | Link User | Label: Relationship Manager |
| client_services_officer | Link User | |
| source (standard) | Link CRM Lead Source | Lead source or referred by |
| client_since | Date | |
| investor_account_number | Data, unique if set | |
| risk_rating | Select: Low, Medium, High | |
| preferred_contact_method | Select: Phone Call, WhatsApp, Email | |
| communication_preference | Select: Email, Post, Portal | |
| statement_frequency | Select: Monthly, Quarterly, Semi-annual, Annual | |
| source_of_funds | Small Text | |
| investing_on_own_behalf | Select: Yes, No | Individual and Joint only. Recorded only; no UBO rule **[DECIDED, owner]** |
| Bank account fields | See below | One account per client |
| document_folder | Data | Location of scanned files |
| client_remarks | Small Text | |

**Bank account (fields on the Client, section "Bank Account"):** **[DECIDED, owner, after phase 6 review]** One account per client, entered as a form like the Client section. bank_name, bank_country (Link Country), account_holder_name, iban, swift_code ("SWIFT / BIC Code"), account_currency (Link Currency), primary_account (Yes/No), bank_verified ("Is Verified", Yes/No). Optional, always shown in the third column: verification_method (text), verification_date (Date), verified_by (Link User). The account is optional; once any detail is entered, bank name, country, holder name, IBAN and SWIFT / BIC are required. account_currency is read-only and always the system currency (section 5). The Client Bank Account and Client Bank DocTypes were removed.

### 3.2 Prospect (CRM Lead)

"Same as Client, but with no CIF until it is converted." **[DECIDED]**

Add: client_type, contacts (Table: CRM Contacts), an organization link, client_services_officer, converted_client (Link CRM Deal, read only).

- **[VERIFIED]** CRM Lead's `organization` is a Data field. Name the new link field `client_organization` and fill the text field from it.
- **[VERIFIED]** A standard lead requires a first name, and refuses to save without a first name, organization text or email. Fill the standard name, email and phone from the primary contact, or from the organization's first contact, so standard CRM screens keep working.
- Bank details, risk rating, related parties, subscriptions and transactions exist on Client only, as in the diagram.

### 3.3 Contact

| Field | Type | Restricted |
| --- | --- | --- |
| salutation, first_name, middle_name, last_name, gender, designation, phone_nos, email_ids, user | Standard | |
| full_legal_name | Data, as on passport | |
| date_of_birth, place_of_birth | Date, Data | Yes |
| nationality, second_nationality | Link Country | |
| employment_status | Select: Employed, Self-employed, Business Owner, Retired, Not employed | |
| employer, occupation | Data | |
| annual_income_range | Select: Below USD 100k, USD 100k–250k, USD 250k–500k, USD 500k–1M, Above USD 1M | Yes |
| net_worth_range | Select: Below USD 1M, USD 1M–5M, USD 5M–10M, USD 10M–25M, Above USD 25M | Yes |
| source_of_wealth | Select: Salary, Business ownership, Inheritance, Investments, Sale of property, Other | Yes |
| us_person | Select: Yes, No | Yes |
| is_pep, pep_details | Select: Yes, No; Small Text | Yes |
| investor_classification | Select: Accredited Investor, Expert Investor, Retail Investor, To confirm | |
| tax_residencies | Table: Tax Residency | Yes |

"Restricted" means permission level 1. See section 8.

**Tax Residency (child, shared with Organization):** country* (Link Country), tax_id (Data).

Addresses use the standard Address DocType. A mailing address is a second Address record. An address needs line 1, city and country. **[DECIDED]**

### 3.4 Organization (CRM Organization)

Standard: organization_name, address **[VERIFIED]**. There is no standard country field.

The CR number is not a field here; it is the number on the CR Certificate document (3.6). Add these custom fields:

- trading_name (Data)
- legal_form (Select: W.L.L., B.S.C. (c), B.S.C., S.P.C., Fund, Trust, Foundation, Other)
- country_of_incorporation (Link Country), date_of_incorporation (Date)
- business_activity (Data)
- is_regulated (Select: Yes, No), regulator (Data)
- is_listed (Select: Yes, No), stock_exchange (Data)
- annual_revenue_range (Select: Below USD 1M, USD 1M–10M, USD 10M–50M, Above USD 50M)
- fatca_crs_classification (Select: Active NFE, Passive NFE, Financial Institution, Government / Exempt, Other)
- tax_residencies (Table: Tax Residency)
- linked_contacts (Table: Organization Contact)

**Organization Contact (child):** contact* (Link Contact), is_primary (Check), position (Data). No roles here.

**[VERIFIED]** The standard Organization page lists contacts whose Data field `Contact.company_name` equals the organization's name, and adds a contact by setting that field. Keep it in step in both directions so the standard screen stays correct, but treat this child table as the source.

### 3.5 Related Party

**[DECIDED, owner, after phase 6 review]** A related party is a contact who has signing authority on behalf of the client. They are kept as rows of a table on the Client (field `related_parties`), edited on the Client page's Related Parties tab. Roles, ownership % and the UBO and shareholding rules from the first version of this spec were removed.

| Field | Type | Notes |
| --- | --- | --- |
| contact* | Link Contact | |
| contact_name | Data, fetched, read only | |
| signing_authority* | Select: Sole, Joint | |

### 3.6 Client Document and Client Document Type

One record per document. It replaces separate passport, CPR and CR columns and the checklist.

| Field | Type |
| --- | --- |
| document_type* | Link Client Document Type |
| contact | Link Contact |
| organization | Link CRM Organization |
| client | Link CRM Deal |
| subscription | Link Client Subscription (added in phase 4, with that DocType) |
| document_number | Data |
| issuing_country | Link Country |
| expiry_date | Date |
| status* | Select: Pending, Valid, Expired, Missing, Not Applicable |
| file | Attach (private) |

**Client Document Type:** document_type* (unique), applies_to* (Select: Person, Company, Subscription, All), is_mandatory, has_number, has_expiry.

Ship these as fixtures:

| Type | Applies to | Number | Expiry |
| --- | --- | --- | --- |
| Passport | Person | Yes | Yes |
| National ID (CPR) | Person | Yes | Yes |
| Proof of Address | Person | | |
| Source of Wealth Evidence | Person | | |
| CR Certificate | Company | Yes | Yes |
| Memorandum and Articles | Company | | |
| Board Resolution | Company | | |
| Shareholder Register / UBO Declaration | Company | | |
| Authorised Signatory List | Company | | |
| Audited Financial Statements | Company | | |
| Subscription Agreement | Subscription | | |
| Bank Letter / IBAN Certificate | All | | |
| FATCA / CRS Form | All | | |
| Investor Questionnaire | All | | |
| Client Declaration and Data Consent | All | | |

### 3.7 Investment Product

product_name* (unique), issuer, underlying_asset, asset_class* (Select: Private Equity, Real Estate, Private Debt), currency (Link Currency, read-only: always the system currency, section 5), annual_return_percent* (Percent), day_count_basis* (Int, default 360 **[ASSUMED]**), distribution_frequency (Select: Monthly, Quarterly, Semi-annual, Annual; default Quarterly), closing_date (Date), maturity_date (Date), status (Select: Open, Closed, Matured).

Example: SOWA, Real Estate, USD, 10% a year, distributed quarterly.

NAV history (owner's request): child table nav_history (Product NAV: nav_date* Date, nav* Float, 4 decimals), one row per month. latest_nav (Currency) and latest_nav_date are read-only and set from the newest row on save. Rules: NAV above zero, date not in the future, at most one NAV per calendar month. **[ASSUMED]** whether NAV is per unit or for the whole fund; it does not yet feed any calculation.

### 3.8 Client Subscription

client*, product*, commitment_amount* (Currency), currency (fetched from product, so the system currency), units (Float), subscription_date*, agreement_signed (Check), status* (Select: Active, Partially Exited, Fully Exited, Matured), exit_date, remarks.

Show as calculated values, not stored fields: funds received, balance still to be paid, distributions to date.

### 3.9 Investment Transaction (submittable)

| Field | Type | Applies to |
| --- | --- | --- |
| subscription* | Link Client Subscription | All |
| transaction_type* | Select: Funds Added, Distribution | All |
| transaction_date* | Date | Credit date, or period end for a distribution |
| currency | fetched from subscription | All |
| amount* | Currency | Net amount |
| bank_reference | Data | All |
| period_label | Data, e.g. Q1 2026 | Distribution |
| period_start, period_end | Date | Distribution |
| annual_return_percent, day_count_basis | Percent, Int; copied from the product, then frozen | Distribution |
| funding_transaction | Link Investment Transaction | Distribution: the deposit that earned it |
| principal_amount | Currency, read only | Distribution |
| accrual_start | Date, read only | Distribution |
| days | Int, read only | Distribution |
| gross_amount | Currency, read only | Distribution |
| adjustment_amount, adjustment_reason | Currency, Data | Distribution |

Keep the type list easy to extend, for example with Redemption. Do not build redemptions now.

---

## 4. Client and Prospect rules

### 4.1 Client type

| Type | contacts | organization | Related parties |
| --- | --- | --- | --- |
| Individual | Exactly 1 | None | Optional **[ASSUMED]** |
| Joint | 2 or more | None | Optional **[ASSUMED]** |
| Corporate, Trust, Endowment | None; people sit on the organization | Exactly 1, with at least 1 linked contact | At least 1 **[ASSUMED]** |

- The form shows only what applies to the chosen type and offers "Create new" for a contact or organization.
- Always refuse: a second contact on an Individual, the same contact twice on one record.
- Joint: exactly one contact is primary.
- A Prospect may be saved incomplete. The minimums are checked at conversion.
- A Client must always be complete, because it always has a CIF.
- Deals with no client_type (standard CRM records) are left alone.

### 4.2 Conversion: Prospect to Client

A "Convert to Client" action, available when the Prospect is complete. In one database transaction:

1. Check every rule in 4.1, using the related parties entered on the conversion form. List all problems together, not one at a time.
2. Refuse if the Prospect is already converted.
3. Create the Client through the standard conversion function, so emails, calls and notes carry over. Always pass the chosen contact and organization, so it creates no duplicate Contacts or Organizations, and pass `if_converted="Fail"`. **[VERIFIED]**
4. Link the **same** Contact or Organization records.
5. Issue the CIF (4.4).
6. Create the Related Party records. For Corporate, Trust and Endowment, the conversion form lists the organization's linked contacts and asks which of them sign on behalf of the client, and whether Sole or Joint. At least one is needed. For Individual and Joint this step is optional.
7. Set `converted_client` on the Prospect and make the Prospect read only.

If any step fails, nothing is saved.

The standard "Convert to Deal" dialog and bulk action call the same function. Refuse to create a Client from a Prospect that has a client_type unless the request comes through "Convert to Client".

### 4.3 Client name

- Individual: copied from the contact's full_legal_name. Read only.
- Joint: suggested as "Name A & Name B". Editable.
- Corporate, Trust, Endowment: copied from organization_name. Read only.
- If the contact's legal name or the organization's name changes, update the client name.

### 4.4 CIF

- The CRM generates it **[ASSUMED]**: next number from `Ajyad CRM Settings.next_cif`, a whole number the owner sets on the server after import.
- Lock the settings row while reading, so two conversions at once never get the same number.
- Unique, and cannot be changed after it is set. Only the import script may supply an existing CIF.

### 4.5 Related Party

- Each row needs a contact and a signing authority (Sole or Joint).
- The same contact appears once per client.
- Corporate, Trust and Endowment clients need at least one related party (section 12, Q2). A saved client that has none only gets a warning, but removing the last one is refused.

### 4.6 Bank accounts

- Remove spaces from the IBAN, convert to upper case and validate the check digits.
- The same IBAN cannot be on two clients. **[DECIDED, owner]** No exception; the Shared IBAN Allowed field was removed.
- One bank account per client.
- The SWIFT / BIC code is cleaned (spaces removed, upper case) and must be 8 or 11 characters.
- The verification details are optional **[DECIDED, owner]**.
- A warning, not an error, when the IBAN's country differs from the account's country.
- The account currency is the system currency, filled in on save; any other is refused (section 5).

### 4.7 Documents

- Person documents need a contact, Company documents an organization, Subscription documents a subscription.
- KYC documents are optional for a company's ordinary contacts. **[DECIDED]** Whether they are required for signatories, directors and UBOs is for Compliance to confirm.
- A daily job changes Valid to Expired once expiry_date has passed.
- A checklist view on Client shows missing and expired documents for the client, its contacts, its organization and its related parties.

---

## 5. Subscription and transaction rules

- One client can subscribe to many products, and one product has many clients.
- A client may pay in several deposits. Each deposit is its own Funds Added transaction, because each earns from its own credit date.
- Submitted Funds Added transactions cannot total more than the commitment.
- A submitted transaction cannot be edited. Correct it by cancelling and amending.
- Users cannot type in Distribution transactions by hand. They are generated as described in section 6.
- **One currency for the whole system.** **[DECIDED, owner]** Every amount is stored in the currency picked in Frappe's setup wizard (System Settings → Currency; USD for Ajyad). Products, subscriptions, transactions and the client's bank account all use it: the server fills a blank currency with it and refuses any other. Amounts are never converted. Change System Settings → Currency only before any investment record exists; records in the old currency can no longer be saved. **[ASSUMED]** USD when System Settings → Currency is blank. The code is in `ajyad_investment/currency.py`.

---

## 6. Distribution rules

For each submitted deposit credited on or before the period end, on an Active subscription of the product:

```
accrual_start = later of (deposit credit date, period_start)
days          = period_end − accrual_start          (period end minus start, not inclusive)
gross         = principal × annual_return_percent / 100 × days / day_count_basis
gross         = rounded to 2 decimals
amount        = gross + adjustment_amount
```

Flow:

1. On the Product, the user chooses "Generate distributions" and enters the period label, start and end.
2. The system creates one **draft** Distribution transaction per deposit, with the rate and basis copied from the product.
3. The user reviews them in one list with totals, and may enter an adjustment. An adjustment needs a reason.
4. A Sales Manager submits all drafts for that product and period together. If one fails, none is submitted.
5. Cancelling works per transaction.

Checks:

- Refuse to generate if a deposit already has a draft or submitted distribution for an overlapping period.
- Later changes to the product never alter existing transactions.
- The signed director sheet can be attached to the Product as a private file. The CRM does not record individual approvals. See question 4 in section 12.

Test values (10% a year, basis 360):

| Principal | Days | Expected |
| --- | --- | --- |
| 100,000 | 90 | 2,500.00 |
| 120,000 | 45 | 1,500.00 |
| 100,000 | 28 | 777.78 |
| 60,000 and 40,000 as two deposits | 90 | 1,500.00 + 1,000.00 |

Date tests:

- Period 8 May to 6 Aug 2026 gives 90 days. A deposit credited 13 May gives 85 days.
- Period 7 Aug to 5 Nov 2026 gives 90 days. A deposit credited 30 Aug gives 67 days.

---

## 7. Screens

- **Labels:** show Leads as Prospects and Deals as Clients everywhere a user looks. **[DECIDED]** Use translations or property setters, not DocType renames.
- **One client list for all client types.** **[DECIDED]** Columns: CIF, client name, client type, status, country, relationship manager, client since, total commitment. Filters: type, status, manager.
  - Country is the primary contact's nationality, or the organization's country of incorporation.
  - Total commitment counts Active subscriptions, in the system currency (section 5).
  - Respect user permissions. If the query uses SQL, check access explicitly.
- **Client page:** details, contacts or organization, related parties, bank accounts, documents, subscriptions, transactions. Each opens the linked record.
- **Prospect page:** same layout without CIF, bank accounts, risk, related parties, subscriptions and transactions, plus "Convert to Client".
- **Contact page:** every CIF the person is linked to, as owner or related party.
- **Product page:** subscribers, total raised, "Generate distributions", and distributions grouped by period.
- **Reports:** client portfolio (commitment, funds received, distributions to date) and distribution statement per product and period.

**[VERIFY]** which of these the `/crm` frontend supports with form scripts and field layouts, and which need a custom page or a Desk report. Report options to the owner before building a custom frontend.

---

## 8. Permissions

| Role | Access |
| --- | --- |
| System Manager | Full |
| Sales Manager | Full on business records, submit transactions |
| Sales User | Create and edit Prospects, Clients, Contacts, Organizations, Subscriptions. Read transactions. No delete, no submit |
| Compliance (new role) | Read all, edit documents and restricted fields |

- Restricted Contact fields are at permission level 1. Give level 1 to System Manager and Compliance by default. **[ASSUMED]**
- Mask document_number, iban and tax_id for Sales User. **[ASSUMED]**
- Files are always private.
- Turn on change tracking for all main tables. It is off by default for Contact, CRM Organization and Address. **[VERIFIED]**
- Adding a Custom DocPerm to a standard DocType replaces its default permissions, so copy the defaults across first.

---

## 9. Importing the existing clients

One script loads all tabs: `bench --site <site> execute ajyad_investment.importer.run --kwargs "{'path': '...', 'dry_run': True}"`

- One database transaction. Any error rolls back everything. No `frappe.db.commit()` inside the import functions.
- `dry_run=True` by default: full validation, nothing saved.
- Collect all errors and print tab, row and field. Never print the value.
- Safe to run again: match existing records by CIF, IBAN or document number and do not create duplicates.
- Order: products, contacts, organizations, clients, related parties, documents, subscriptions, transactions.

### Workbook layout

In every data tab, row 4 holds the headers, row 5 the hints, row 6 an example row (skip it), and data starts in row 7. Rows below the client rows on Client Master hold a tracker (skip them). Match columns by letter and check the header text; stop if it does not match.

**Client Master**

| Columns | Target |
| --- | --- |
| A, B, C | cif, client_type, client_name |
| D, E, F, G | deal_owner, client_services_officer, status, client_since |
| H, I, J, K | investor_account_number, preferred_contact_method, communication_preference, statement_frequency |
| L, M | source, client_remarks |
| N to T | Skip (calculated) |

**Individual Details → Contact**

| Columns | Target |
| --- | --- |
| A | Client reference |
| B, C, D, E, F, G | salutation, first_name, middle_name, last_name, full_legal_name, gender |
| H, I, J, K | date_of_birth, place_of_birth, nationality, second_nationality |
| L, M | National ID document: number, expiry |
| N | Skip (calculated) |
| O, P, Q | Passport document: number, issuing_country, expiry |
| R, S, T, U | Phone numbers (R is the country code) |
| V, W, X | Email addresses |
| Y, Z, AA | Address: line, city, country |
| AB | Mailing address (second Address record) |
| AC, AD, AE | employment_status, employer, occupation |
| AF, AG, AH | annual_income_range, net_worth_range, source_of_wealth |
| AI | Client.source_of_funds |
| AJ, AK | Tax Residency: country, tax_id |
| AL, AM, AN, AO | us_person, is_pep, pep_details, investor_classification |
| AP | Client.investing_on_own_behalf |
| AQ | Not imported; counted in a warning **[DECIDED, owner]** |
| AR | Skip (calculated) |

**Corporate Details → Organization**

| Columns | Target |
| --- | --- |
| A, B, C, D | Client reference, organization_name, trading_name, legal_form |
| E, H | CR Certificate document: number, expiry |
| F, G, I | country_of_incorporation, date_of_incorporation, business_activity |
| J, K, L | Address: line, city, country |
| M, N, O, P | Primary linked contact: name, position, mobile, email |
| Q, R, S, T | is_regulated, regulator, is_listed, stock_exchange |
| U, V | annual_revenue_range, Client.source_of_funds |
| W, X, Y | Tax Residency: country, tax_id; fatca_crs_classification |
| Z | Skip (calculated) |

**Related Parties**

| Columns | Target |
| --- | --- |
| A, B | client. B (role text) is not kept **[DECIDED, owner]** |
| C, D, E, I | Contact: full_legal_name, nationality, date_of_birth, is_pep |
| F, G | ID document: number, expiry |
| H | Not kept |
| J | signing_authority. A row without Sole or Joint is skipped with a warning |
| K, L | Contact: mobile, email |
| M | Skip (calculated) |

**Bank Details**

| Columns | Target |
| --- | --- |
| A | client |
| B, C, F | bank_name, country, swift_code |
| D | account_holder_name. Warn if it differs from the client name; if blank, use the client name and warn |
| (rows) | One row per client. A second row for the same client stops the import |
| E, G, H, I | iban, currency (must be the system currency; blank means the system currency), is_primary (Yes/No), is_verified (Yes/No) |
| J, K, L | verification_method, verification_date, verified_by |
| M | Skip (calculated) |

**KYC & Compliance**

| Columns | Target |
| --- | --- |
| A, B | client, risk_rating |
| K, L, M | Documents: Investor Questionnaire, FATCA / CRS Form, Client Declaration and Data Consent (Completed = Valid) |
| C to J, N | Phase 2. Do not import; report how many cells hold a value |
| O | Skip (calculated) |

**Investments**

| Columns | Target |
| --- | --- |
| A, B, C | client, product, asset_class |
| D, E, F, G, H | commitment_amount, units, currency (must be the system currency, and so must the product), subscription_date, agreement_signed |
| I, J | Skip. Distributions come from the transactions file |
| K, L, M | Skip. Empty in the source |
| N, O, P | status, maturity or exit date, remarks |
| Q | Skip (calculated) |

For column O: if the status is Active, treat the date as the product's maturity date and report it for the owner to confirm. Otherwise it is the subscription's exit_date.

**Document Checklist**

| Columns | Target |
| --- | --- |
| A | client |
| B to F | Status of Passport, National ID, Proof of Address, Bank Letter, Source of Wealth Evidence |
| G, H, S | Duplicate expiry dates. Compare with the other tabs and report differences |
| I, J, K | Status of FATCA / CRS Form, Investor Questionnaire, Subscription Agreement |
| L to R | Status of CR Certificate, Memorandum and Articles, Board Resolution, Shareholder Register, IDs of related parties, Authorised Signatory List, Audited Financial Statements |
| T | Client.document_folder |
| U, V | Skip (calculated) |

### Known data problems

| Problem | Handling |
| --- | --- |
| Client reference is blank on Individual Details | Match full_legal_name to Client Master exactly, ignoring case and extra spaces. Stop if there is no match or more than one |
| First and last name are mostly blank | Use full_legal_name for first_name. Do not guess a split |
| The mobile number repeats the country code | Do not add the code twice. Trim spaces |
| "N/A" typed as text | Treat as blank |
| Text with leading or trailing spaces, including city, IBAN and SWIFT | Trim |
| A relationship manager is spelled two ways | Use a name-to-User mapping file that the owner fills in. Stop on an unknown name |
| One SWIFT code has an invalid format | Stop and report the row |
| IBAN country differs from bank country on some rows | Warn only |
| Verified accounts have no method or date | Warn only |
| Related Parties lists client references but no people | Skip rows with no name. The "at least 1" rule becomes a warning during import |
| Client Type list has trailing spaces and "Endownment" | Clean to Trust and Endowment |
| An address has a line but no city or country | Error: city and country are mandatory **[DECIDED]**. Report the row; the import rolls back |

### Transactions file

The workbook does not hold individual deposits. The owner fills in a separate `transactions.csv`: `cif, product, credit_date, amount, bank_reference`. Load each row as a submitted Funds Added transaction.

Then recreate the two past quarters with "Generate distributions", not by typing in amounts. Two investors in the second quarter are missing from the workbook and must be added first.

Check these totals on the company server after import:

| Period | Deposits | Principal (USD) | Distribution (USD) |
| --- | --- | --- | --- |
| 8 May to 6 Aug 2026 | 15 | 6,685,000 | 142,663 after adjustments of −325 in total |
| 7 Aug to 5 Nov 2026 | 18 | 7,818,000 | 185,694 |

The adjustments are on three lines of the first quarter. The reason is not known yet, so the owner must supply it.

---

## 10. Out of scope for now

- Compliance check, screening and KYC reviews (phase 2) **[DECIDED]**
- Client portal and client logins
- Product valuations and NAV
- Redemptions
- Payment files to banks

Leave room for these but do not build them.

---

## 11. Build order

| Phase | Build | Done when |
| --- | --- | --- |
| 0 | App, `.gitignore`, CI, report on the installed CRM's fields and conversion function | The owner has seen the report (done) |
| 1 | Contact, Organization, Documents, Bank master, fixtures | A clean site installs and migrates; tests pass |
| 2 | Client and Prospect fields, type rules, client name, client statuses | Every rule in 4.1 and 4.3 is tested for all five types |
| 3 | Related Party, bank accounts, conversion, CIF | Conversion keeps the same contacts and organization; a corporate prospect cannot convert without a related party; two conversions at once get different CIFs; a failed one saves nothing |
| 4 | Product, Subscription, Transaction, generating distributions | All values in section 6 match |
| 5 | Labels, forms, client list, reports, permissions | Each role is tested for what it can and cannot see |
| 6 | Import script with a dummy workbook | Dry run saves nothing; a real run loads all tabs; running twice creates no duplicates; one bad row rolls back everything |

Create the dummy workbook in code, with at least one Individual, one Joint and one Corporate client. Never copy it from the real file.

Ask before starting phase 5 if the client list needs a custom frontend page.

---

## 12. Questions still open

Build the default, and make each one easy to change.

| # | Question | Default used here |
| --- | --- | --- |
| 1 | Do prospects need related parties before conversion? | No, as in the diagram. Their people are listed on the organization, and roles are entered at conversion |
| 2 | Is a related party required? | Corporate, Trust and Endowment: yes. Individual and Joint: no |
| 3 | Who issues the CIF? | The CRM, next number in sequence |
| 4 | Should the CRM record each director's approval of a quarter? | No, not in the diagram. If wanted, add a Distribution Run table with one record per product and quarter, holding the approvals and grouping its transactions |
| 5 | Is the return always actual days ÷ 360? | Yes; both past quarters match it |
| 6 | Does Ajyad accept joint clients? | Yes; none exist today |
| 7 | The first quarter ends 6 August and the second starts 7 August, so one day earns nothing. Is that intended? | Yes, follow the past sheets |
| 8 | Is "Maturity / Exit Date" a product date or a client date? | Active: product. Otherwise: subscription |
| 9 | Which client statuses apply? | **Answered:** Active, Dormant, Suspended, Closed **[DECIDED]**. Open part: their status types (Active as Open, Dormant and Suspended as On Hold, Closed as Won) |
| 10 | Which documents are required for signatories, directors and UBOs? | Show as a warning until Compliance confirms |
| 11 | Who may see restricted fields, ID numbers and IBANs? | System Manager and Compliance |
| 12 | Can a company be a shareholder of a corporate client? | Not supported; people only |
| 13 | Must the client's bank account be in the system currency too, even when the real account is in another currency? | Yes, as the owner asked that every record use the one currency. If a client's real account is in BHD, the CRM cannot record that |
