// Ajyad Capital: the Add Subscription form on an investment client (ajyad_investment app).
// The client is filled in; the product's currency is taken from the product. The server checks
// every subscription rule before saving.
import { renderFieldLayoutDialog } from '@/utils/renderFieldLayoutDialog'
import { call } from 'frappe-ui'

const column = (name, fields) => ({ name, fields })
const section = (name, columns, label = '') => ({ name, label, columns })

export function addSubscription(client) {
  return renderFieldLayoutDialog({
    title: __('Add Subscription'),
    size: 'xl',
    defaults: {
      status: 'Active',
      subscription_date: new Date().toISOString().slice(0, 10),
    },
    tabs: [
      {
        name: 'subscription',
        label: '',
        sections: [
          section('main', [
            column('left', [
              {
                fieldname: 'product',
                fieldtype: 'Link',
                options: 'Investment Product',
                label: __('Product'),
                reqd: 1,
              },
              {
                fieldname: 'commitment_amount',
                fieldtype: 'Float',
                label: __('Commitment Amount'),
                description: __("In the product's currency"),
                reqd: 1,
              },
              {
                fieldname: 'units',
                fieldtype: 'Float',
                label: __('Units'),
              },
            ]),
            column('right', [
              {
                fieldname: 'subscription_date',
                fieldtype: 'Date',
                label: __('Subscription Date'),
                reqd: 1,
              },
              {
                fieldname: 'status',
                fieldtype: 'Select',
                label: __('Status'),
                options: 'Active\nPartially Exited\nFully Exited\nMatured',
                reqd: 1,
              },
              {
                fieldname: 'agreement_signed',
                fieldtype: 'Check',
                label: __('Agreement Signed'),
              },
            ]),
          ]),
          section('notes', [
            column('notes_column', [
              {
                fieldname: 'remarks',
                fieldtype: 'Small Text',
                label: __('Remarks'),
              },
            ]),
          ]),
        ],
      },
    ],
    submitLabel: __('Add'),
    cancelLabel: __('Cancel'),
    async onSubmit(data) {
      try {
        await call('frappe.client.insert', {
          doc: {
            doctype: 'Client Subscription',
            client,
            product: data.product,
            commitment_amount: data.commitment_amount,
            units: data.units || null,
            subscription_date: data.subscription_date,
            status: data.status,
            agreement_signed: data.agreement_signed ? 1 : 0,
            remarks: data.remarks || null,
          },
        })
      } catch (err) {
        // The form stays open and shows the server's reason.
        throw new Error(
          err.messages?.join(' ') || err.message || __('Could not add.'),
          { cause: err },
        )
      }
    },
  })
}
