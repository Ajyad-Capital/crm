// Ajyad Capital: the Add Related Party form on an investment client (ajyad_investment app).
// It adds a new contact, or an existing one, as a person who signs on behalf of the client.
// The server checks every related-party rule again before saving.
import { renderFieldLayoutDialog } from '@/utils/renderFieldLayoutDialog'
import { call } from 'frappe-ui'

const column = (name, fields) => ({ name, fields })
const section = (name, columns, label = '') => ({ name, label, columns })
const NEW = "eval:doc.person_source != 'Existing contact'"

export function addRelatedParty(client) {
  return renderFieldLayoutDialog({
    title: __('Add Related Party'),
    size: 'lg',
    defaults: { person_source: 'New contact' },
    tabs: [
      {
        name: 'related_party',
        label: '',
        sections: [
          section('source', [
            column('source_column', [
              {
                fieldname: 'person_source',
                fieldtype: 'Select',
                label: __('Person'),
                options: 'New contact\nExisting contact',
              },
            ]),
            column('signing_column', [
              {
                fieldname: 'signing_authority',
                fieldtype: 'Select',
                label: __('Signing Authority'),
                options: '\nSole\nJoint',
                reqd: 1,
              },
            ]),
          ]),
          section('existing', [
            column('existing_column', [
              {
                fieldname: 'contact',
                fieldtype: 'Link',
                options: 'Contact',
                label: __('Contact'),
                depends_on: "eval:doc.person_source == 'Existing contact'",
                mandatory_depends_on:
                  "eval:doc.person_source == 'Existing contact'",
              },
            ]),
          ]),
          section('new_names', [
            column('first_column', [
              {
                fieldname: 'first_name',
                fieldtype: 'Data',
                label: __('First Name'),
                depends_on: NEW,
                mandatory_depends_on: NEW,
              },
              {
                fieldname: 'email',
                fieldtype: 'Data',
                options: 'Email',
                label: __('Email'),
                depends_on: NEW,
              },
            ]),
            column('last_column', [
              {
                fieldname: 'last_name',
                fieldtype: 'Data',
                label: __('Last Name'),
                depends_on: NEW,
              },
              {
                fieldname: 'mobile',
                fieldtype: 'Data',
                options: 'Phone',
                label: __('Mobile'),
                depends_on: NEW,
              },
            ]),
          ]),
        ],
      },
    ],
    submitLabel: __('Add'),
    cancelLabel: __('Cancel'),
    async onSubmit(data) {
      const existing = data.person_source === 'Existing contact'
      try {
        await call('ajyad_investment.related_parties.add_related_party', {
          client,
          signing_authority: data.signing_authority,
          ...(existing
            ? { contact: data.contact }
            : {
                first_name: data.first_name,
                last_name: data.last_name,
                email: data.email,
                mobile: data.mobile,
              }),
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
