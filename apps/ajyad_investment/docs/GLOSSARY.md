# Glossary

Shared names for the screens, parts and records of the Ajyad investment CRM. Use them when asking
for a change ("on the **Client page**, in the **Related Parties tab**, add a column to the
**related parties list**"). Names in **bold** are the ones to use.

## Places

| Name | What it is |
| --- | --- |
| **CRM** (or **/crm**) | The main app the team works in: http://ajyad-test.localhost:8080/crm on the test site |
| **Desk** (or **/app**) | Frappe's admin screens: http://ajyad-test.localhost:8000/app. Products, distributions, reports, settings |
| **Sidebar** | The menu on the left of the CRM: Prospects, Clients, Contacts, Organizations, Notes, Tasks… |
| **Prospects list** / **Clients list** | The lists opened from the sidebar |
| **Products list** | Sidebar → **Products**: every investment product, with filters, sorting and columns like the Clients list. Clicking a product opens its **Product page**; **Create** opens a new product in Desk |

## The Product page

What opens when you click a product in the Products list (`/crm/products/<product>`).

| Name | What it is |
| --- | --- |
| **Side panel** | The product's name, status badge and asset class, then the **Product Details** section (asset class, status, currency, annual return, day count basis, distribution frequency, issuer, underlying asset, closing and maturity dates, **Latest NAV** and its date), editable in place except the currency (always the **system currency**) and the NAV |
| **Headline figures** | Three tiles above the tabs: **Subscribers** (clients with a subscription), **Total commitment** and **Funds received** (sums over every subscription, in the system currency; hover for the exact amount) |
| **Page tabs** | **Clients Subscribed**, **NAV History** |
| **Clients Subscribed tab** | The **subscribed clients list**: client, CIF, commitment, subscribed on, status, funds received, balance to pay, distributions. A search box and a status filter above it. Click a row to open the client |
| **NAV** | Net asset value, one figure per product per month (month-end). Up to 4 decimals, in the system currency. The newest one is the product's **Latest NAV**, also a column in the Products list |
| **NAV History tab** | Every monthly NAV, newest first: month, NAV date, NAV, and **Change** from the month before (green up, red down). Row menu → **Remove** |
| **Add NAV** | Button on the NAV History tab; a popup with NAV Date (starts at last month's end) and NAV. Refused if that month already has a NAV, the date is in the future, or the NAV is not above zero |
| **Distributions button** | Top right; opens the product in Desk to generate and review distributions |
| **Test site** | `ajyad-test.localhost`, holding dummy data only |
| **Demo data** | The dummy records loaded for you to look at: clients 70001–70004, Dummy Import Fund, two dummy prospects |

## The Client page

What opens when you click a client in the Clients list.

| Name | What it is |
| --- | --- |
| **Header** | The top bar: the breadcrumb (Clients / client name) and the **status button** (Active, Dormant, Suspended, Closed) |
| **Page tabs** | The row of tabs: **Data**, Activity, Comments, **Related Parties**, **Subscriptions**, Calls, Tasks, Notes, Attachments |
| **Data tab** | The client's details, in sections: |
| — **Client section** | CIF, client type, client name, client since, owner, officer, account number, risk rating, country, total commitment, own-behalf, source of funds |
| — **Preferences and records section** | Contact method, communication preference, statement frequency, document folder, remarks |
| — **Bank Account section** | The client's one bank account, as a form in three columns: bank name, country, holder name, IBAN · SWIFT / BIC, currency (the client's own account currency, any currency, information only), primary, verified · verification method, date, verified by |
| — (CRM's **Details** section) | Hidden on the Data tab: organization, industry, website, territory, probability… The organization is still in the side panel |
| — **Related Records panel** | The list of the client's documents, with links into Desk |
| **Related Parties tab** | The people who sign on behalf of the client |
| — **Related parties list** | A list like the Clients list. Columns: Name, Signing Authority, Mobile, Email; click a row to open the Contact page |
| — **Filters** | Above the list: a **search box** (name, mobile or email) and a **signing authority filter** (All, Sole, Joint), with **Clear** |
| — **Add Related Party button** | Top right of the tab; opens the **Add Related Party form** |
| — **Row menu** (⋯) | At the end of each row: **Make Sole / Make Joint**, **Remove** |
| **Subscriptions tab** | The client's **subscriptions list**: product, commitment, subscribed on, status, funds received, balance to pay, distributions. Click a row to open the product; **Add Subscription** opens the **Add Subscription form** |
| — **Add Subscription form** | A popup: Product, Commitment Amount, Units, Subscription Date, Status, Agreement Signed, Remarks. The client is filled in and the currency is the system currency |
| **Side panel** | The narrow column beside the page tabs. Its top line shows the client's **CIF** (click to copy); below are the client's contacts or organization and other details |

### Add Related Party form

| Name | What it is |
| --- | --- |
| **Person** | Choose **New contact** (creates a contact) or **Existing contact** (picks one) |
| **Signing Authority** | Sole or Joint |
| **New contact fields** | First Name, Last Name, Email, Mobile |
| **Contact** | The contact picker, for an existing contact |

## Other pages

| Name | What it is |
| --- | --- |
| **Prospect page** | A prospect's page. The **Prospect section** (client type, organization, officer, converted client) and the **Contacts section** |
| **Convert to Client button** / **Convert to Client form** | On the Prospect page; turns the prospect into a client and asks who signs for a company |
| **Contact page** | A person's page. The **Investor Details section**, and the **Clients tab** listing every client the person belongs to or signs for |
| **Organization page** | A company's page, with the **Company Details section** and its contacts |
| **Product form** (Desk) | An Investment Product in Desk. Its **Distributions** menu has **Generate** and **Review** |
| **Distribution review** | The table that lists a quarter's draft distributions with totals and a button to submit them all |
| **Client Portfolio report** / **Distribution Statement report** | The two reports in Desk |

## Records

| Name | In the system | What it is |
| --- | --- | --- |
| **Prospect** | CRM Lead | A possible client, before conversion |
| **Client** | CRM Deal | A converted client, with a CIF |
| **CIF** | `cif` | The client's number, issued on conversion and never changed |
| **Client type** | `client_type` | Individual, Joint, Corporate, Trust or Endowment |
| **Contact** | Contact | A person |
| **Organization** | CRM Organization | A company, trust or endowment |
| **Related party** | Related Party (rows on the Client) | A contact who signs on behalf of the client |
| **Signing authority** | `signing_authority` | **Sole** (signs alone) or **Joint** (signs together with another) |
| **Bank account** | Fields on the Client | Where distributions are paid; one per client |
| **Document** | Client Document | A KYC document (passport, CR certificate…) with its status and expiry |
| **Investment product** | Investment Product | A fund or deal clients subscribe to |
| **Subscription** | Client Subscription | A client's commitment to a product |
| **Transaction** | Investment Transaction | A subscription payment, distribution or redemption |
| **Distribution run** | The drafts made by Generate | One quarter's distributions for one product |

## Work terms

| Name | What it is |
| --- | --- |
| **Spec** | `docs/CRM_BUILD_SPEC.md`, the build plan and your decisions |
| **Phase** | One step of the spec's build order (0–6); each has notes in `docs/phase-N-notes.md` |
| **Import** | Loading the client workbook (phase 6). You run it on the company server; I only use a dummy workbook |
| **Dry run** | An import that checks everything and saves nothing |
| **System currency** | The one currency every amount is stored in: System Settings → Currency in Desk, picked in Frappe's setup wizard (USD). Products, subscriptions, transactions, NAVs and imported investments use it; any other is refused, and nothing is converted. The bank account currency is separate: information only, any currency |
| **Migrate** | Applying code changes to a site's database (`bench migrate`) |
