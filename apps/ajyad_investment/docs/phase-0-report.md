# Phase 0 report

Inspected against Frappe 16.65.0 and Frappe CRM 16.8.0 (branch `investments-production`).
These findings override the build spec where they differ.

## Owner decisions

| # | Topic | Decision |
| --- | --- | --- |
| 1 | Client statuses | Exactly four: **Active, Dormant, Suspended, Closed**. They replace the default CRM Deal statuses on the site. |
| 2 | Where the app lives | In the CRM fork's repository, under `apps/ajyad_investment`. Changes go on a feature branch off `investments-production`. |
| 3 | Address city and country | Mandatory. An import row without them is an error and rolls back the import. |
| 4 | CRM Product | Investment Product stays a separate DocType. The standard Products tab is hidden on Clients and Prospects. |

### Status types (assumed, easy to change)

Each CRM Deal Status has a type. Only the type **Lost** changes behaviour: it requires a lost
reason. The `closed_date` field is set only for a status literally named "Won", so none of the
four statuses touch it.

| Status | Type |
| --- | --- |
| Active | Won |
| Dormant | On Hold |
| Suspended | On Hold |
| Closed | Won |

None of them uses Lost, so no client ever asks for a lost reason.

## Field names in the installed code

| Spec item | Code |
| --- | --- |
| Client `contacts` | Table of CRM Contacts: `contact`, `full_name`, `email`, `mobile_no`, `phone`, `gender`, `is_primary`. |
| Client `organization` | Link CRM Organization. Also the Deal's **title field**; a property setter must point the title at `client_name`. |
| Client `lead`, `deal_owner`, `source`, `status` | As in the spec. `status` is a mandatory link to CRM Deal Status. |
| Deal fields filled from the lead | `lead_name`, `first_name`, `last_name`, `organization_name`, `contact` (Link Contact), `email`, `mobile_no`, `phone`. |
| Prospect `organization` | **Data**, not a link. The new link field is `client_organization`; `organization` is filled from it. |
| Prospect `first_name` | **Mandatory**. A lead also refuses to save without a first name, organization text or email. Both are met by filling the standard fields from the primary contact or the organization's first contact. |
| Contact `company_name` | Data. The standard Organization page lists contacts whose `company_name` equals the organization name, one value per contact. Organization Contact is the source; `company_name` is kept in step. |
| Organization `address` | Link Address. CRM Organization has no country field. |
| Address mandatory fields | `address_type`, `address_line1`, `city`, `country`. |
| Change tracking | On for CRM Lead and CRM Deal. **Off** for Contact, CRM Organization and Address; property setters turn it on. |

## The conversion function

`crm.fcrm.doctype.crm_lead.crm_lead.convert_to_deal(lead, doc, deal, existing_contact, existing_organization, if_converted)`

- It does not commit, so it runs inside one transaction. It locks the lead row with `FOR UPDATE`.
- Without `existing_contact` it creates a new Contact from the lead's name, email and phone.
  "Convert to Client" must always pass the chosen contact. Passing one also overwrites the
  lead's name, email and mobile from that contact.
- Without `existing_organization` it matches or creates an organization from the lead's
  `organization` text. "Convert to Client" must always pass the linked organization.
- It sets the new deal's contacts to that one contact, then applies the `deal` argument, so
  Joint passes the full list and Corporate passes an empty list.
- Lead fields whose name matches a Deal field are copied. Custom fields with the same label and
  type are matched too. `client_type` and `client_services_officer` therefore carry over when
  they have the same name on both.
- The default `if_converted="Create"` makes a second deal from a converted lead.
  "Convert to Client" passes `"Fail"`.
- It sets the lead's status to "Qualified" if that status exists, and emits the
  `crm.lead_converted` automation event.
- The standard "Convert to Deal" dialog and the bulk-convert action call it directly. A server
  hook must refuse to create a Client from a Prospect with a `client_type` unless the request
  comes through "Convert to Client".
