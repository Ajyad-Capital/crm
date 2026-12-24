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
        iconLeft="lucide-plus"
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
    <div v-else class="flex min-h-0 flex-1 flex-col pb-8">
      <div class="mb-3 flex flex-wrap items-center gap-2">
        <TextInput
          v-model="search"
          class="w-60"
          type="text"
          :placeholder="__('Search name, mobile or email')"
        >
          <template #prefix>
            <span
              class="lucide-search size-4 text-ink-gray-5"
              aria-hidden="true"
            />
          </template>
        </TextInput>
        <Select v-model="signing" class="w-44" :options="signingOptions" />
        <Button
          v-if="search || signing"
          variant="ghost"
          :label="__('Clear')"
          @click="clearFilters"
        />
        <span class="ml-auto text-sm text-ink-gray-5">
          {{ __('{0} of {1}', [rows.length, parties.data.length]) }}
        </span>
      </div>
      <div
        v-if="!rows.length"
        class="flex flex-1 flex-col items-center justify-center gap-2 py-10 text-base text-ink-gray-5"
      >
        {{ __('No related parties match these filters') }}
      </div>
      <ListView
        v-else
        :columns="columns"
        :rows="rows"
        :options="{
          getRowRoute: (row) => ({
            name: 'Contact',
            params: { contactId: row.name },
          }),
          selectable: false,
          showTooltip: true,
          resizeColumn: false,
        }"
        row-key="name"
      >
        <ListHeader class="!mx-0">
          <ListHeaderItem
            v-for="column in columns"
            :key="column.key"
            :item="column"
          />
        </ListHeader>
        <ListRows
          v-slot="{ column, item, row }"
          class="!mx-0"
          :rows="rows"
          doctype="Contact"
        >
          <ListRowItem
            :item="item"
            :align="column.align"
            class="overflow-hidden"
          >
            <template #prefix>
              <Avatar
                v-if="column.key === 'contact_name'"
                class="flex items-center"
                :label="item.label"
                size="sm"
              />
              <PhoneIcon
                v-else-if="column.key === 'mobile_no' && item.label"
                class="h-4 w-4"
              />
            </template>
            <template #default="{ label }">
              <Badge
                v-if="column.key === 'signing_authority'"
                :label="__(label)"
                :theme="label === 'Sole' ? 'blue' : 'orange'"
              />
              <div
                v-else-if="column.key === 'actions'"
                class="flex w-full justify-end"
                @click.stop.prevent
              >
                <Dropdown :options="rowOptions(row)" placement="right">
                  <Button variant="ghost" icon="lucide-more-horizontal" />
                </Dropdown>
              </div>
              <div v-else class="truncate text-base">{{ label }}</div>
            </template>
          </ListRowItem>
        </ListRows>
      </ListView>
    </div>
  </div>
</template>
<script setup>
// Ajyad Capital: the related parties of an investment client (ajyad_investment app) — the
// contacts who sign on its behalf, Sole or Joint. Each change is saved through the server,
// which checks the related-party rules.
import ContactsIcon from '@/components/Icons/ContactsIcon.vue'
import PhoneIcon from '@/components/Icons/PhoneIcon.vue'
import ListRows from '@/components/ListViews/ListRows.vue'
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import { addRelatedParty } from '@/components/Activities/addRelatedParty'
import { useDocument } from '@/data/document'
import {
  Avatar,
  Badge,
  Dropdown,
  Select,
  TextInput,
  call,
  createResource,
  toast,
} from 'frappe-ui'
import {
  ListView,
  ListHeader,
  ListHeaderItem,
  ListRowItem,
} from 'frappe-ui/experimental'
import { computed, ref } from 'vue'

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

const columns = [
  { label: __('Name'), key: 'contact_name', width: '14rem' },
  { label: __('Signing Authority'), key: 'signing_authority', width: '10rem' },
  { label: __('Mobile'), key: 'mobile_no', width: '11rem' },
  { label: __('Email'), key: 'email_id', width: '16rem' },
  { label: '', key: 'actions', width: '4rem', align: 'right' },
]

// The list keys rows by `name`: the contact.
// Filters, applied in the browser: the list holds one client's related parties.
const search = ref('')
const signing = ref('')
const signingOptions = [
  { label: __('All signing authorities'), value: '' },
  { label: __('Sole'), value: 'Sole' },
  { label: __('Joint'), value: 'Joint' },
]

function clearFilters() {
  search.value = ''
  signing.value = ''
}

const rows = computed(() => {
  const text = search.value.trim().toLowerCase()
  return (parties.data || [])
    .filter((r) => !signing.value || r.signing_authority === signing.value)
    .filter(
      (r) =>
        !text ||
        [r.contact_name, r.mobile_no, r.email_id].some((v) =>
          (v || '').toLowerCase().includes(text),
        ),
    )
    .map((r) => ({ ...r, name: r.contact, actions: '' }))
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
      icon: 'lucide-edit-2',
      onClick: () =>
        run(
          'set_signing_authority',
          { contact: row.contact, signing_authority: other },
          __('Signing authority changed'),
        ),
    },
    {
      label: __('Remove'),
      icon: 'lucide-trash-2',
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
