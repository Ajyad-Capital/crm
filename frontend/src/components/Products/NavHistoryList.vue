<template>
  <!-- Ajyad Capital: an investment product's monthly NAVs (ajyad_investment app). -->
  <div class="flex h-full min-h-0 flex-col px-3 sm:px-5">
    <div class="my-3 flex items-center justify-between">
      <div class="text-base text-ink-gray-6">
        {{ __('One NAV per month, newest first.') }}
      </div>
      <Button
        :label="__('Add NAV')"
        variant="solid"
        iconLeft="lucide-plus"
        @click="add"
      />
    </div>
    <div
      v-if="history.loading && !history.data"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-2xl-medium text-ink-gray-6"
    >
      <LoadingIndicator class="h-6 w-6" />
      <span>{{ __('Loading...') }}</span>
    </div>
    <div
      v-else-if="!history.data?.length"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-xl-medium text-ink-gray-5"
    >
      <LucideTrendingUp class="h-10 w-10" />
      <span>{{ __('No NAV recorded yet') }}</span>
    </div>
    <ListView
      v-else
      :columns="columns"
      :rows="rows"
      :options="{ selectable: false, showTooltip: true, resizeColumn: false }"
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
        doctype="Product NAV"
      >
        <ListRowItem :item="item" :align="column.align" class="overflow-hidden">
          <template #default="{ label }">
            <span
              v-if="column.key === 'change'"
              class="text-base"
              :class="changeClass(row.change_percent)"
            >
              {{ label }}
            </span>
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
</template>
<script setup>
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import ListRows from '@/components/ListViews/ListRows.vue'
import { addNav } from '@/components/Products/addNav'
import { formatDate } from '@/utils'
import { formatCurrency } from '@/utils/numberFormat'
import LucideTrendingUp from '~icons/lucide/trending-up'
import { Button, Dropdown, call, toast } from 'frappe-ui'
import {
  ListView,
  ListHeader,
  ListHeaderItem,
  ListRowItem,
} from 'frappe-ui/experimental'
import { computed } from 'vue'

const props = defineProps({
  product: { type: String, required: true },
  currency: { type: String, default: '' },
  history: { type: Object, required: true },
})

const emit = defineEmits(['changed'])

const columns = [
  { label: __('Month'), key: 'month', width: '10rem' },
  { label: __('NAV Date'), key: 'nav_date', width: '9rem' },
  { label: __('NAV'), key: 'nav', width: '10rem', align: 'right' },
  { label: __('Change'), key: 'change', width: '8rem', align: 'right' },
  { label: '', key: 'actions', width: '4rem', align: 'right' },
]

const rows = computed(() =>
  (props.history.data || []).map((r) => ({
    name: r.name,
    change_percent: r.change_percent,
    month: new Date(r.nav_date).toLocaleDateString(undefined, {
      month: 'long',
      year: 'numeric',
    }),
    nav_date: formatDate(r.nav_date, '', true),
    nav: formatCurrency(r.nav, '', props.currency, 4),
    change:
      r.change_percent == null
        ? '—'
        : `${r.change_percent > 0 ? '+' : ''}${r.change_percent.toFixed(2)}%`,
    actions: '',
  })),
)

function changeClass(value) {
  if (value == null || value === 0) return 'text-ink-gray-5'
  return value > 0 ? 'text-ink-green-6' : 'text-ink-red-5'
}

async function add() {
  const data = await addNav(props.product, props.currency)
  if (data) {
    toast.success(__('NAV added'))
    emit('changed')
  }
}

function rowOptions(row) {
  return [
    {
      label: __('Remove'),
      icon: 'lucide-trash-2',
      onClick: async () => {
        try {
          await call('ajyad_investment.products.remove_nav', {
            product: props.product,
            row: row.name,
          })
          toast.success(__('NAV removed'))
        } catch (err) {
          toast.error(err.messages?.join(' ') || err.message)
        }
        emit('changed')
      },
    },
  ]
}
</script>
