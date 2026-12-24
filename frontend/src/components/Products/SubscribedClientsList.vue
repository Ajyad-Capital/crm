<template>
  <!-- Ajyad Capital: the clients subscribed to an investment product (ajyad_investment app). -->
  <div class="flex h-full min-h-0 flex-col px-3 sm:px-5">
    <div
      v-if="subscriptions.loading && !subscriptions.data"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-2xl-medium text-ink-gray-6"
    >
      <LoadingIndicator class="h-6 w-6" />
      <span>{{ __('Loading...') }}</span>
    </div>
    <div
      v-else-if="!subscriptions.data?.length"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-xl-medium text-ink-gray-5"
    >
      <DealsIcon class="h-10 w-10" />
      <span>{{ __('No clients have subscribed yet') }}</span>
    </div>
    <template v-else>
      <div class="my-3 flex flex-wrap items-center gap-2">
        <TextInput
          v-model="search"
          class="w-60"
          type="text"
          :placeholder="__('Search client or CIF')"
        >
          <template #prefix>
            <span
              class="lucide-search size-4 text-ink-gray-5"
              aria-hidden="true"
            />
          </template>
        </TextInput>
        <Select v-model="status" class="w-44" :options="statusOptions" />
        <Button
          v-if="search || status"
          variant="ghost"
          :label="__('Clear')"
          @click="clearFilters"
        />
        <span class="ml-auto text-sm text-ink-gray-5">
          {{ __('{0} of {1}', [rows.length, subscriptions.data.length]) }}
        </span>
      </div>
      <div
        v-if="!rows.length"
        class="flex flex-1 items-center justify-center py-10 text-base text-ink-gray-5"
      >
        {{ __('No clients match these filters') }}
      </div>
      <ListView
        v-else
        :columns="columns"
        :rows="rows"
        :options="{
          getRowRoute: (row) => ({
            name: 'Deal',
            params: { dealId: row.client },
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
          v-slot="{ column, item }"
          class="!mx-0"
          :rows="rows"
          doctype="Client Subscription"
        >
          <ListRowItem
            :item="item"
            :align="column.align"
            class="overflow-hidden"
          >
            <template #default="{ label }">
              <Badge
                v-if="column.key === 'status' && label"
                :label="__(label)"
                :theme="statusTheme(label)"
              />
              <div v-else class="truncate text-base">{{ label }}</div>
            </template>
          </ListRowItem>
        </ListRows>
      </ListView>
    </template>
  </div>
</template>
<script setup>
import DealsIcon from '@/components/Icons/DealsIcon.vue'
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import ListRows from '@/components/ListViews/ListRows.vue'
import { formatDate } from '@/utils'
import { formatCurrency } from '@/utils/numberFormat'
import { Badge, Select, TextInput } from 'frappe-ui'
import {
  ListView,
  ListHeader,
  ListHeaderItem,
  ListRowItem,
} from 'frappe-ui/experimental'
import { computed, ref } from 'vue'

const props = defineProps({
  subscriptions: { type: Object, required: true },
})

const columns = [
  { label: __('Client'), key: 'client_name', width: '14rem' },
  { label: __('CIF'), key: 'cif', width: '6rem' },
  {
    label: __('Commitment'),
    key: 'commitment',
    width: '10rem',
    align: 'right',
  },
  { label: __('Subscribed On'), key: 'subscription_date', width: '9rem' },
  { label: __('Status'), key: 'status', width: '9rem' },
  {
    label: __('Funds Received'),
    key: 'funds_received',
    width: '10rem',
    align: 'right',
  },
  {
    label: __('Balance to Pay'),
    key: 'balance_to_pay',
    width: '10rem',
    align: 'right',
  },
  {
    label: __('Distributions'),
    key: 'distributions_to_date',
    width: '10rem',
    align: 'right',
  },
]

// Filters, applied in the browser: the list holds one product's subscriptions.
const search = ref('')
const status = ref('')
const statusOptions = [
  { label: __('All statuses'), value: '' },
  ...['Active', 'Partially Exited', 'Fully Exited', 'Matured'].map((s) => ({
    label: __(s),
    value: s,
  })),
]

function clearFilters() {
  search.value = ''
  status.value = ''
}

const money = (row, key) =>
  row[key] == null ? '' : formatCurrency(row[key], '', row.currency)

const rows = computed(() => {
  const text = search.value.trim().toLowerCase()
  return (props.subscriptions.data || [])
    .filter((r) => !status.value || r.status === status.value)
    .filter(
      (r) =>
        !text ||
        [r.client_name, r.cif].some((v) =>
          String(v || '')
            .toLowerCase()
            .includes(text),
        ),
    )
    .map((r) => ({
      name: r.name,
      client: r.client,
      client_name: r.client_name || r.client,
      cif: r.cif || '',
      commitment: money(r, 'commitment_amount'),
      subscription_date: formatDate(r.subscription_date, '', true),
      status: r.status,
      funds_received: money(r, 'funds_received'),
      balance_to_pay: money(r, 'balance_to_pay'),
      distributions_to_date: money(r, 'distributions_to_date'),
    }))
})

function statusTheme(value) {
  return (
    {
      Active: 'green',
      'Partially Exited': 'orange',
      'Fully Exited': 'gray',
      Matured: 'blue',
    }[value] || 'gray'
  )
}
</script>
