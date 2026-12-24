// Ajyad Capital: the Add Related Party form on an investment client (ajyad_investment app).
// The server checks every related-party rule again when the record is saved.
import { renderFieldLayoutDialog } from '@/utils/renderFieldLayoutDialog'
import { call } from 'frappe-ui'

export const RELATED_PARTY_ADDED = 'ajyad:related-party-added'

const ROLES = [
  'Authorised Signatory',
  'Director',
  'Shareholder',
  'UBO',
  'Authorised to Receive Information',
]

const roleField = (role, i) => ({
  fieldname: `role_${i}`,
  fieldtype: 'Check',
  label: __(role),
})

export function addRelatedParty(client) {
  return renderFieldLayoutDialog({
    title: __('Add Related Party'),
    size: 'lg',
    tabs: [
      {
        name: 'related_party',
        label: '',
        sections: [
          {
            name: 'person',
            label: '',
            columns: [
              {
                name: 'person_column',
                fields: [
                  {
                    fieldname: 'contact',
                    fieldtype: 'Link',
                    options: 'Contact',
                    label: __('Person'),
                    reqd: 1,
                  },
                ],
              },
            ],
          },
          {
            name: 'roles',
            label: __('Roles'),
            columns: [
              { name: 'roles_left', fields: ROLES.slice(0, 3).map(roleField) },
              {
                name: 'roles_right',
                fields: ROLES.slice(3).map((role, i) => roleField(role, i + 3)),
              },
            ],
          },
          {
            name: 'terms',
            label: '',
            columns: [
              {
                name: 'ownership_column',
                fields: [
                  {
                    fieldname: 'ownership_percent',
                    fieldtype: 'Percent',
                    label: __('Ownership %'),
                    depends_on: 'eval:doc.role_2 || doc.role_3',
                  },
                ],
              },
              {
                name: 'signing_column',
                fields: [
                  {
                    fieldname: 'signing_authority',
                    fieldtype: 'Select',
                    label: __('Signing Authority'),
                    options: '\nSole\nJoint\nN/A',
                    depends_on: 'eval:doc.role_0',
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
      const roles = ROLES.filter((_, i) => data[`role_${i}`])
      if (!roles.length) throw new Error(__('Choose at least one role.'))
      try {
        await call('frappe.client.insert', {
          doc: {
            doctype: 'Related Party',
            client,
            contact: data.contact,
            roles: roles.map((role) => ({ role })),
            ownership_percent: roles.some((r) =>
              ['Shareholder', 'UBO'].includes(r),
            )
              ? data.ownership_percent || null
              : null,
            signing_authority: roles.includes('Authorised Signatory')
              ? data.signing_authority || null
              : null,
          },
        })
      } catch (err) {
        // The dialog stays open and shows the server's reason.
        throw new Error(
          err.messages?.join(' ') || err.message || __('Could not add.'),
          { cause: err },
        )
      }
      window.dispatchEvent(
        new CustomEvent(RELATED_PARTY_ADDED, { detail: { client } }),
      )
    },
  })
}
