# Phase 2 notes

Built: the Client fields on CRM Deal and the Prospect fields on CRM Lead, the client-type rules
(4.1), the client name (4.3) and the four client statuses.

## Client statuses

Active, Dormant, Suspended and Closed replace the default deal statuses on install, and on an
existing site through a patch. A default status that deals still use is kept and reported, so
the owner can move those deals first and migrate again.

Each status needs a type, and the CRM acts on it:

| Status | Type | Why |
| --- | --- | --- |
| Active | Open | A new deal with no status takes the first Open status. With no Open status, creating any deal fails. |
| Dormant | On Hold | |
| Suspended | On Hold | |
| Closed | Won | Moving a deal to a Won status records `closed_date`. |

No status is Lost, because Lost demands a lost reason. This replaces the phase 0 suggestion
(Active as Won), which would have broken every new deal. **[ASSUMED]**

## Rules

Rules apply only to records with a client type. Standard CRM deals and leads are left alone.

| | Client (always) | Prospect (always) | Prospect (at conversion, phase 3) |
| --- | --- | --- | --- |
| Same contact twice | Refused | Refused | Refused |
| Individual with 2+ contacts | Refused | Refused | Refused |
| Individual or Joint with an organization | Refused | Refused | Refused |
| Company type with contacts of its own | Refused | Refused | Refused |
| More than one primary contact | Refused | Refused | Refused |
| Individual with no contact | Refused | Allowed | Refused |
| Joint with fewer than 2 contacts, or not exactly 1 primary | Refused | Allowed | Refused |
| Company type with no organization, or one with no linked contact | Refused | Allowed | Refused |

All problems are listed together in one message. The same check is reused at conversion.

An organization used by a company client cannot lose its last linked contact.

## Choices to confirm

| # | Choice | Why |
| --- | --- | --- |
| 1 | A Prospect refuses the wrong kind of link (an organization on Individual or Joint, contacts on a company type), not only duplicates and a second Individual contact. | The table in 4.1 says "None" for these. They are contradictions, not gaps, so waiting for conversion would only hide them. **[ASSUMED]** |
| 2 | When a contact's legal name is blank, the client name uses the contact's display name. | Imported contacts may lack a legal name; a blank client name would be worse. **[ASSUMED]** |
| 3 | A Joint name puts the primary contact first, then the rest in table order: "A & B & C". | The spec only shows two names. |
| 4 | A Joint name follows a legal-name change only while it still equals the suggested name. A name the user typed is kept. | The spec says the Joint name is editable. |
| 5 | `first_name` on CRM Lead is no longer mandatory (property setter). The CRM still refuses a lead with no name, organization or email. | A company prospect may have no contact yet. |
| 6 | The Prospect's standard name, email and phone are overwritten from the primary contact (or the organization's primary or first linked contact) on every save. | The contact is the source; the copy only feeds standard screens. |

## Left for later phases

- The related-party minimum for company clients, and "investing on own behalf = No needs a UBO": phase 3, with Related Party.
- CIF issuing, uniqueness rules and immutability: phase 3. The field exists, read only and unique; blanks do not clash.
- Bank accounts on the Client: phase 3.
- Labels (Prospect, Client, Relationship Manager), pointing the Deal title at `client_name`, hiding the Products tab, and form layouts in `/crm`: phase 5.
