# Phase 3 notes

Built: Related Party (since redefined as signatories only, see phase-5-notes "Changes after review"), client bank accounts, the CIF, and Convert to Client.

## Done-when checks

| Check | Test |
| --- | --- |
| Conversion keeps the same contacts and organization | `test_conversion`: Individual, Joint and all three company types. No Contact or Organization is created. |
| A company prospect cannot convert without a related party | `test_company_without_related_party_cannot_convert`, for Corporate, Trust and Endowment. |
| Two conversions at once get different CIFs | `test_cif_concurrency`: two conversions on two database connections. The first holds the CIF lock for a second; the second waits and gets the next number. With the lock removed, the test fails with a duplicate CIF. |
| A failed conversion saves nothing | `test_failed_conversion_saves_nothing`: fails after the client and related party exist. No client, no related party, the CIF counter is unchanged, and the prospect is untouched. |

## How conversion works

`ajyad_investment.conversion.convert_to_client(prospect, related_parties)` runs inside a
savepoint:

1. Locks the prospect and refuses one that is already converted.
2. Checks the 4.1 minimums and every related party from the form, and lists all problems in one
   message.
3. Issues the CIF.
4. Calls CRM's `convert_to_deal` with the prospect's own contact and organization and
   `if_converted="Fail"`, so notes, emails and calls carry over and nothing is duplicated.
5. Creates the related parties and checks the client's minimums again.
6. Sets `converted_client`. From then on the prospect is read only.

`conversion_contacts(prospect)` lists a company prospect's linked contacts, for the conversion
form in phase 5.

CRM's own "Convert to Deal" and bulk convert are refused for a prospect with a client type.

## CIF

Set **Ajyad CRM Settings > Next CIF** on the server after the import, above the highest imported
CIF. Conversion refuses to run until it is set. A number an import already used is skipped.

The settings row is locked while read and updated in place. Frappe's `set_single_value` deletes
and re-inserts the row, which deadlocked against a second conversion waiting for the lock; the
concurrency test found this.

## Choices to confirm

| # | Choice | Why |
| --- | --- | --- |
| 1 | An Authorised Signatory needs Sole or Joint signing authority; N/A is refused. | N/A contradicts the role. **[ASSUMED]** |
| 2 | A shared IBAN is allowed per bank account row by ticking "Shared IBAN Allowed". Only a user with the Compliance role can tick it, and the row records who did. | The spec says Compliance may allow it but not how. **[ASSUMED]** |
| 3 | An IBAN whose country differs from the bank's country warns on every save, not only in the import. | Same information is useful when typing. |
| 4 | Saving a client that is already missing its related-party minimum only warns, unless the save itself changes client type, organization or "investing on own behalf". | Clients imported without related parties (allowed as a warning in section 9) must still be editable, for example by CRM's own updates. New gaps are refused. |
| 5 | An Individual or Joint prospect with text in the standard Organization field cannot convert until it is cleared. | CRM's conversion would otherwise create an organization from that text. |
| 6 | Conversion does not set `client_since`. | Not specified; the import supplies it for existing clients. |
| 7 | A related party's contact does not have to be one of the organization's linked contacts. | Not specified. The conversion form offers the linked contacts. |

## Open item

A Client can still be created directly as a new deal with a client type and no CIF. The spec
creates clients only by conversion or import. Phase 5 can hide that path in the UI; say if the
server should refuse it too.
