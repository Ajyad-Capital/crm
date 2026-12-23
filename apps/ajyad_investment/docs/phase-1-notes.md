# Phase 1 notes

Built: Contact and Organization custom fields, Tax Residency, Organization Contact, Client
Document, Client Document Type (15 types as fixtures), Client Bank, change tracking on Contact,
CRM Organization and Address.

## Choices to confirm

| # | Choice | Why |
| --- | --- | --- |
| 1 | A document whose type applies to "All" needs at least one link: contact, organization or client. | The spec gives links for Person, Company and Subscription only. A document linked to nothing cannot appear on any checklist. **[ASSUMED]** |
| 2 | Client Document has no `subscription` field yet. A Subscription document is refused until phase 4 adds the field with the Client Subscription DocType. | Frappe refuses a link to a DocType that does not exist. |
| 3 | The restricted Contact fields are at permission level 1, but no role has level 1 yet. Until phase 5 adds it for System Manager and Compliance, only Administrator sees them. | Section 8 is built in phase 5. |
| 4 | New DocTypes give System Manager and Sales Manager full access and Sales User create, read and write. Client Document Type is read only except for System Manager. | Provisional, until phase 5 sets the roles. |
| 5 | A SWIFT code is cleaned (spaces removed, upper case) and must be 8 or 11 characters: 4 letters, 2 letters, 2 letters or digits, optional 3 letters or digits. It cannot change after the bank is saved. | Section 9 says an invalid SWIFT stops the import. |
| 6 | On an organization, the same contact cannot appear twice, and at most one linked contact is primary. | Mirrors rule 4.1 for clients. |

## Organization contacts and `Contact.company_name`

The Organization Contact table is the source. It is kept in step with `company_name` in both
directions:

- Linking a contact to an organization sets its `company_name`, unless it already names another
  organization that lists the person.
- Unlinking moves `company_name` to another organization that lists the person, or clears it.
- Setting `company_name` from the standard CRM screens adds or removes the row.
- Renaming an organization updates `company_name`.
- A `company_name` that is not an organization's name is left alone.
