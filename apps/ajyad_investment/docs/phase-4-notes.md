# Phase 4 notes

Built: Investment Product, Client Subscription, Investment Transaction (submittable), and
generating, reviewing and submitting distributions. Client Document now links to a subscription.

## Done-when check: section 6 values

All values match, both through the calculation directly and through the full
generate-and-submit flow (`test_distributions`):

| Principal | Days | Expected | Result |
| --- | --- | --- | --- |
| 100,000 | 90 | 2,500.00 | 2,500.00 |
| 120,000 | 45 | 1,500.00 | 1,500.00 |
| 100,000 | 28 | 777.78 | 777.78 |
| 60,000 + 40,000 as two deposits | 90 | 1,500.00 + 1,000.00 | 1,500.00 + 1,000.00 |

| Date case | Expected | Result |
| --- | --- | --- |
| 8 May to 6 Aug 2026 | 90 days | 90 |
| Deposit 13 May in that period | 85 days | 85 |
| 7 Aug to 5 Nov 2026 | 90 days | 90 |
| Deposit 30 Aug in that period | 67 days | 67 |

The calculation uses exact decimals and rounds half up to 2 decimals.

## How distributions work

Server functions in `ajyad_investment.distributions`, for the Product page in phase 5:

| Function | Does | Who |
| --- | --- | --- |
| `generate_distributions(product, period_label, period_start, period_end)` | One draft per submitted deposit credited by the period end, on Active subscriptions. Rate and basis are copied from the product. Refuses the whole run if any deposit already has a draft or submitted distribution for an overlapping period. | Create permission on Investment Transaction (Sales Manager, System Manager) |
| `get_distribution_run(product, period_label)` | The rows and totals, for review. | Read permission |
| `submit_distributions(product, period_label)` | Submits every draft of the period together. If one fails, none is submitted. | Submit permission (Sales Manager, System Manager) |

- A distribution cannot be typed in. Principal, accrual start, days, gross and amount are always
  recomputed; only the adjustment and its reason can be entered, and an adjustment needs a reason.
- Period, deposit, rate and basis cannot change after generation. Changing the product later does
  not alter existing distributions.
- A single distribution cannot be submitted on its own, except an amended one.
- Cancel and amend work per transaction.

## Transactions

- Submitted Funds Added cannot total more than the commitment. The subscription row is locked
  while checking, so two deposits submitted at once are counted one after the other.
- Submitted transactions cannot be edited.
- A deposit with a submitted distribution cannot be cancelled (Frappe's link check).
- The transaction type cannot change after saving.

## Subscriptions

Funds received, balance still to be paid and distributions to date are calculated on the fly
(virtual fields), from submitted transactions only.

## Choices to confirm

| # | Choice | Why |
| --- | --- | --- |
| 1 | A subscription's client must be a deal with a client type. | Subscriptions belong to clients, not standard CRM deals. **[ASSUMED]** |
| 2 | Commitment must be more than zero and cannot drop below the funds received. | Follows from the commitment rule in section 5. |
| 3 | Day count basis must be positive and the annual return cannot be negative. | Division by the basis. |
| 4 | A deposit credited on the period end is included with 0 days and 0.00. | "Credited on or before the period end" (section 6). |
| 5 | Permissions are provisional until phase 5: Sales Manager and System Manager have full access and can submit transactions; Sales User reads transactions and products and can create and edit subscriptions. | Section 8 is built in phase 5. |

## Left for phase 5

- The Product page: subscribers, total raised, "Generate distributions", the review list with
  totals, and distributions grouped by period.
- Making files attached to a Product (the signed director sheet) private, with the other
  file rules in section 8.
