// Ajyad Capital: the Add NAV form on an investment product (ajyad_investment app). The server
// checks the NAV rules (one per month, more than zero, not in the future) before saving.
import { renderFieldLayoutDialog } from '@/utils/renderFieldLayoutDialog'
import { call } from 'frappe-ui'

export function addNav(product, currency) {
  return renderFieldLayoutDialog({
    title: __('Add NAV'),
    size: 'md',
    defaults: { nav_date: lastDayOfPreviousMonth() },
    tabs: [
      {
        name: 'nav',
        label: '',
        sections: [
          {
            name: 'nav_section',
            label: '',
            columns: [
              {
                name: 'nav_column',
                fields: [
                  {
                    fieldname: 'nav_date',
                    fieldtype: 'Date',
                    label: __('NAV Date'),
                    description: __('One NAV per month'),
                    reqd: 1,
                  },
                  {
                    fieldname: 'nav',
                    fieldtype: 'Float',
                    label: currency ? __('NAV ({0})', [currency]) : __('NAV'),
                    reqd: 1,
                  },
                ],
              },
            ],
          },
        ],
      },
    ],
    submitLabel: __('Add'),
    cancelLabel: __('Cancel'),
    async onSubmit(data) {
      try {
        await call('ajyad_investment.products.add_nav', {
          product,
          nav_date: data.nav_date,
          nav: data.nav,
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

function lastDayOfPreviousMonth() {
  const now = new Date()
  const last = new Date(now.getFullYear(), now.getMonth(), 0)
  const pad = (n) => String(n).padStart(2, '0')
  return `${last.getFullYear()}-${pad(last.getMonth() + 1)}-${pad(last.getDate())}`
}
