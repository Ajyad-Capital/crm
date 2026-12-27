# Phase 6 notes: importing the existing clients

Built: `ajyad_investment.importer`, which loads every tab of the client workbook plus
`transactions.csv`, and a dummy workbook built in code for the tests
(`tests/dummy_workbook.py`). The real workbook was never opened.

The owner chose these answers at the start of the phase:

| Question | Choice |
| --- | --- |
| Mailing address (Individual Details AB) is one cell | Saved as a second address with the home address's city and country, and listed as a warning to check |
| Products need a return % and basis that the workbook lacks | Products must exist before the import; the import checks asset class and currency agree |
| Expected header texts | Written from the spec in `importer/config.py`; a dry run lists every header that differs |
| Person documents from the checklist on a Joint client | A record for each holder |

## Done-when check

| Check | Test | Result |
| --- | --- | --- |
| A dry run saves nothing | `test_dry_run_saves_nothing` | Record counts are unchanged after a dry run that created everything |
| A real run loads all tabs | `test_real_run_loads_all_tabs` | Individual, Joint, Corporate and Endowment clients, with contacts, organizations, addresses, related parties, documents, bank accounts, subscriptions and transactions |
| Running twice creates no duplicates | `test_running_twice_creates_no_duplicates` | Same counts after the second run; every transaction matched |
| One bad row rolls back everything | `test_one_bad_row_rolls_back_everything` | An address without a city: the import fails and no record exists |

Also tested: errors name the tab, row and column but never the value; a changed header stops the
import before any row is read; a header corrections file; the blank client reference rule.
Breaking the rollback, the CIF matching or the value hiding makes these tests fail.

## Running it on the company server

1. Create each investment product in Desk (name, asset class, currency, return %, basis, maturity
   date).
2. Put the workbook, `users.csv` and `transactions.csv` in a folder outside the app and outside
   git, for example `/home/frappe/import_data/`.
   - `users.csv`: `name,user`, one line per way a relationship manager, client services officer or
     verifier is written in the workbook, mapped to their User (email). An unknown name stops the
     import.
   - `transactions.csv`: `cif,product,credit_date,amount,bank_reference`, one line per deposit.
3. Dry run (the default):
   ```bash
   bench --site <site> execute ajyad_investment.importer.run --kwargs "{'path': '/home/frappe/import_data/workbook.xlsx', 'user_map': '/home/frappe/import_data/users.csv', 'transactions': '/home/frappe/import_data/transactions.csv'}"
   ```
4. If headers differ, the report shows the header found for each. Correct `importer/config.py`, or
   put corrections in a JSON file such as `{"Bank Details": {"E": "IBAN No."}}` and add
   `'headers': '/home/frappe/import_data/headers.json'`.
5. Fix every error the dry run lists in the workbook, and read the warnings.
6. Run again with `'dry_run': False`. If any row fails, nothing is saved.
7. Recreate the two past quarters on each Product page with **Distributions → Generate**, add the
   three first-quarter adjustments with their reasons, check the totals against spec section 9,
   then submit. Add the two second-quarter investors missing from the workbook first.

The report never prints a cell value, except the text of a header row, which holds no client data.

## How each tab is read

- **Client Master:** rows end at the first empty row; the tracker below is skipped. The CIF must be
  digits. Client types are cleaned ("Joint ", "Endownment"). Statuses must be one of the four.
  An unknown source is added to the source list with a warning.
- **Individual Details:** a blank client reference is matched to the client name by full legal
  name, exactly; no match or several is an error. First name is the legal name when first and last
  are blank. The country code is not added twice. National ID and passport become documents.
  Column AQ (UBO names) is not imported; the rows are counted in a warning.
- **Corporate Details:** the CR number becomes a CR Certificate document. The primary contact is
  linked to the organization.
- **Related Parties:** only people with signing authority (column J, Sole or Joint) are imported;
  other rows are skipped with a warning. Role text (B) and ownership (H) are not kept. Rows with no
  name are skipped with a warning. The ID number becomes a National ID if it is 9 digits,
  otherwise a Passport.
- **Bank Details:** the account is kept on the client, one per client; a second row for the
  same client stops the import. Bank name, country, holder name and SWIFT / BIC are stored with it. A bad SWIFT code stops the import. A
  holder name different from the client name, a blank holder name (the client name is used) and
  IBAN country differences are warnings. Primary and Verified become Yes or No.
- **KYC & Compliance:** risk rating, and three documents ("Completed" means Valid). Phase 2 columns
  are counted, not imported.
- **Investments:** for an Active subscription, column O is reported as the product's maturity date
  to confirm; otherwise it is the exit date.
- **Document Checklist:** statuses become status-only documents; a numbered document from another
  tab is kept and a different status is a warning. Expiry dates that differ from the other tabs
  are warnings. Column P (IDs of related parties) has no document type and is only counted.
- **Matching on a second run:** clients by CIF, contacts by ID document number or legal name on
  the same client or organization, organizations by CR number or name, bank accounts by IBAN,
  documents by number (or type and owner), subscriptions by client, product and date, and
  transactions by subscription, date, amount and reference.

## Choices to confirm

1. **Document status words:** Completed, Received, Valid and Yes mean Valid; Pending, In progress
   and Requested mean Pending; Missing, Not received and No mean Missing. Any other word stops the
   import; add it in `config.DOCUMENT_STATUS`.
2. **Related party ID type:** 9 digits is taken as a CPR, anything else as a passport.
3. **Country spellings** such as "Bahraini" or "UAE" are mapped in `config.COUNTRY_ALIASES`.
4. **Salutation and gender** values that do not exist are left blank with a warning.
5. **Clients created by the import** keep the CIF from the workbook; Next CIF moves past the
   highest one.


## Made-up demo data

`ajyad_investment.demo` builds a made-up workbook in the real layout and loads it through the
importer, for development sites only (the site needs `allow_tests`). No value comes from the
real workbook: names carry "Dummy", emails use example.com, IBANs use the made-up bank code DUMY,
CIFs are 71001–71028.

    bench --site ajyad-test.localhost execute ajyad_investment.demo.load

It creates four demo products, 28 clients (12 Individual, 4 Joint, 7 Corporate, 3 Trust,
2 Endowment) with contacts, organizations, signatories, documents, bank accounts, subscriptions
and deposits, then quarterly distributions: Q1–Q4 2025 submitted, Q1 2026 left as drafts for the
Review screen. `test_demo` checks the workbook still imports with no errors or warnings.

## System currency (after phase 6)

The owner asked that every amount use one currency: the one picked in Frappe's setup wizard
(System Settings → Currency), USD for Ajyad. See spec section 5.

- `ajyad_investment/currency.py` reads it (USD when blank, **[ASSUMED]**). Investment Product,
  Client Subscription and Investment Transaction fill a blank currency with it and refuse any
  other. The product currency field is read-only.
- The import refuses an Investments currency (column F) that is not the system currency, and a
  product saved in another currency.
- The client's bank account currency is not covered (owner's answer): it records which currency
  the client's own account is in, any currency, and plays no part in a calculation. The import
  accepts any known currency code for it (Bank Details G).
- The demo data uses the system currency for everything; the Bahrain Income Fund is no longer BHD.
- Records saved in another currency before the change can no longer be saved; there is no
  conversion. Set System Settings → Currency before creating products.
- Tests use `get_system_currency()`, never a fixed code, so they pass whatever the site's currency.
  `test_currency` covers each rule; with each rule removed in turn, a test fails.
