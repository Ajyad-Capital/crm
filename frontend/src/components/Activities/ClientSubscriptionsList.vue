<template>
  <!-- Ajyad Capital: an investment client's subscriptions (ajyad_investment app). -->
  <div class="flex h-full min-h-0 flex-col">
    <div
      class="flex shrink-0 items-center justify-between py-3 text-lg-medium sm:pb-4 sm:pt-8"
    >
      <div class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">
        {{ __('Subscriptions') }}
      </div>
      <Button
        :label="__('Add Subscription')"
        variant="solid"
        iconLeft="lucide-plus"
        @click="addSubscription"
      />
    </div>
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
      <LucidePackage class="h-10 w-10" />
      <span>{{ __('No subscriptions yet') }}</span>
    </div>
    <div v-else class="flex min-h-0 flex-1 flex-col pb-8">
      <ListView
        :columns="columns"
        :rows="rows"
        :options="{
          getRowRoute: (row) => ({
            name: 'Product',
            params: { productId: row.product },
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
    </div>
  </div>
</template>
<script setup>
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import ListRows from '@/components/ListViews/ListRows.vue'
import { formatDate } from '@/utils'
import { formatCurrency } from '@/utils/numberFormat'
import LucidePackage from '~icons/lucide/package'
import { addSubscription as addSubscriptionForm } from '@/components/Activities/addSubscription'
import { Badge, createResource, toast } from 'frappe-ui'
import {
  ListView,
  ListHeader,
  ListHeaderItem,
  ListRowItem,
} from 'frappe-ui/experimental'
import { computed } from 'vue'

const props = defineProps({
  deal: { type: String, required: true },
})

const subscriptions = createResource({
  url: 'ajyad_investment.products.get_client_subscriptions',
  params: { client: props.deal },
  cache: ['clientSubscriptions', props.deal],
  auto: true,
})

const columns = [
  { label: __('Product'), key: 'product', width: '16rem' },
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

const money = (row, key) =>
  row[key] == null ? '' : formatCurrency(row[key], '', row.currency)

const rows = computed(() =>
  (subscriptions.data || []).map((r) => ({
    name: r.name,
    product: r.product,
    commitment: money(r, 'commitment_amount'),
    subscription_date: formatDate(r.subscription_date, '', true),
    status: r.status,
    funds_received: money(r, 'funds_received'),
    balance_to_pay: money(r, 'balance_to_pay'),
    distributions_to_date: money(r, 'distributions_to_date'),
  })),
)

async function addSubscription() {
  const data = await addSubscriptionForm(props.deal)
  if (data) {
    toast.success(__('Subscription added'))
    subscriptions.reload()
  }
}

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
