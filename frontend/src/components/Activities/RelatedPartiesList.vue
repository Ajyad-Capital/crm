<template>
  <div class="flex h-full min-h-0 flex-col">
    <div
      class="flex shrink-0 items-center justify-between py-3 text-lg-medium sm:pb-4 sm:pt-8"
    >
      <div class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">
        {{ __('Related Parties') }}
      </div>
      <Button
        :label="__('Add Related Party')"
        variant="solid"
        iconLeft="plus"
        @click="add"
      />
    </div>
    <p class="mb-4 text-base text-ink-gray-6">
      {{ __('The people who sign on behalf of this client.') }}
    </p>
    <div
      v-if="parties.loading && !parties.data"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-2xl-medium text-ink-gray-6"
    >
      <LoadingIndicator class="h-6 w-6" />
      <span>{{ __('Loading...') }}</span>
    </div>
    <div
      v-else-if="!parties.data?.length"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-xl-medium text-ink-gray-5"
    >
      <ContactsIcon class="h-10 w-10" />
      <span>{{ __('No related parties yet') }}</span>
    </div>
    <div v-else class="overflow-x-auto pb-8">
      <table class="w-full text-left text-base">
        <thead>
          <tr class="border-b text-sm text-ink-gray-5">
            <th class="py-2 pr-4 font-normal">{{ __('Name') }}</th>
            <th class="py-2 pr-4 font-normal">{{ __('Signing Authority') }}</th>
            <th class="py-2 pr-4 font-normal">{{ __('Mobile') }}</th>
            <th class="py-2 pr-4 font-normal">{{ __('Email') }}</th>
            <th class="w-10 py-2"></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in parties.data"
            :key="row.contact"
            class="border-b text-ink-gray-8 hover:bg-surface-gray-1"
          >
            <td class="py-2.5 pr-4">
              <router-link
                :to="{ name: 'Contact', params: { contactId: row.contact } }"
                class="font-medium hover:underline"
              >
                {{ row.contact_name }}
              </router-link>
            </td>
            <td class="py-2.5 pr-4">
              <Badge
                :label="__(row.signing_authority)"
                :theme="row.signing_authority === 'Sole' ? 'blue' : 'orange'"
              />
            </td>
            <td class="py-2.5 pr-4">{{ row.mobile_no || '' }}</td>
            <td class="py-2.5 pr-4">{{ row.email_id || '' }}</td>
            <td class="py-2.5 text-right">
              <Dropdown :options="rowOptions(row)" placement="right">
                <Button variant="ghost" icon="more-horizontal" />
              </Dropdown>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
<script setup>
// Ajyad Capital: the related parties of an investment client (ajyad_investment app) — the
// contacts who sign on its behalf, Sole or Joint. Each change is saved through the server,
// which checks the related-party rules.
import ContactsIcon from '@/components/Icons/ContactsIcon.vue'
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import { addRelatedParty } from '@/components/Activities/addRelatedParty'
import { useDocument } from '@/data/document'
import { Badge, Dropdown, call, createResource, toast } from 'frappe-ui'

const props = defineProps({
  deal: { type: String, required: true },
})

const API = 'ajyad_investment.related_parties.'
const { document } = useDocument('CRM Deal', props.deal)

const parties = createResource({
  url: API + 'get_related_parties',
  params: { client: props.deal },
  auto: true,
})

function refresh() {
  parties.reload()
  // Keep the rest of the Client page (its Data tab) in step.
  document.reload?.()
}

async function add() {
  const data = await addRelatedParty(props.deal)
  if (data) {
    toast.success(__('Related party added'))
    refresh()
  }
}

async function run(method, params, message) {
  try {
    await call(API + method, { client: props.deal, ...params })
    toast.success(message)
  } catch (err) {
    toast.error(err.messages?.join(' ') || err.message)
  }
  refresh()
}

function rowOptions(row) {
  const other = row.signing_authority === 'Sole' ? 'Joint' : 'Sole'
  return [
    {
      label: __('Make {0}', [__(other)]),
      icon: 'edit-2',
      onClick: () =>
        run(
          'set_signing_authority',
          { contact: row.contact, signing_authority: other },
          __('Signing authority changed'),
        ),
    },
    {
      label: __('Remove'),
      icon: 'trash-2',
      onClick: () =>
        run(
          'remove_related_party',
          { contact: row.contact },
          __('Related party removed'),
        ),
    },
  ]
}
</script>
