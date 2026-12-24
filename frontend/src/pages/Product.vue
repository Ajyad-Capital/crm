<template>
  <!-- Ajyad Capital: an investment product (ajyad_investment app). The side panel holds the
       product's details; the page tabs hold what belongs to it. -->
  <LayoutHeader v-if="product.doc">
    <template #left-header>
      <Breadcrumbs :items="breadcrumbs" />
    </template>
    <template #right-header>
      <Button
        :label="__('Distributions')"
        iconLeft="lucide-external-link"
        :tooltip="__('Generate and review distributions in Desk')"
        @click="openInDesk"
      />
    </template>
  </LayoutHeader>
  <div v-if="product.doc" ref="parentRef" class="flex h-full">
    <Resizer
      :parent="$refs.parentRef"
      class="flex h-full flex-col overflow-hidden border-r"
    >
      <div class="flex items-center gap-4 border-b p-5">
        <div
          class="flex size-12 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-6"
        >
          <LucidePackage class="size-6" />
        </div>
        <div class="flex min-w-0 flex-col gap-1.5">
          <div class="truncate text-3xl-medium text-ink-gray-9">
            {{ product.doc.name }}
          </div>
          <div class="flex items-center gap-1.5">
            <Badge
              v-if="product.doc.status"
              :label="__(product.doc.status)"
              :theme="statusTheme(product.doc.status)"
            />
            <span
              v-if="product.doc.asset_class"
              class="text-sm text-ink-gray-6"
            >
              {{ __(product.doc.asset_class) }}
            </span>
          </div>
        </div>
      </div>
      <div
        v-if="sections.data"
        class="flex flex-1 flex-col justify-between overflow-hidden"
      >
        <SidePanelLayout
          :sections="sections.data"
          doctype="Investment Product"
          :docname="product.doc.name"
          @reload="sections.reload"
          @beforeFieldChange="() => product.save.submit()"
        />
      </div>
    </Resizer>
    <div class="flex min-w-0 flex-1 flex-col overflow-hidden">
      <div class="grid shrink-0 grid-cols-1 gap-3 border-b p-5 sm:grid-cols-3">
        <div
          v-for="stat in stats"
          :key="stat.label"
          class="rounded-lg border px-4 py-3"
        >
          <div class="text-sm text-ink-gray-5">{{ stat.label }}</div>
          <Tooltip :text="stat.exact">
            <div class="mt-1 text-2xl-semibold text-ink-gray-9">
              {{ stat.value }}
            </div>
          </Tooltip>
        </div>
      </div>
      <Tabs
        v-model="activeTab"
        as="div"
        :tabs="tabs"
        class="flex flex-1 overflow-hidden flex-col [&_[role='tablist']]:gap-7.5 [&_[role='tablist']]:px-5 [&_[role='tablist']::-webkit-scrollbar]:h-0 [&_[role='tablist']]:min-h-[45px] [&>[role='tabpanel']:not([hidden])]:flex [&>[role='tabpanel']:not([hidden])]:grow [&>[data-slot=tab-list]]:overflow-x-auto [&_[data-slot=tab-indicator]]:translate-y-0 [&>[data-slot=tab-panel]]:min-h-0 [&>[data-slot=tab-panel]]:flex-col [&>[data-slot=tab-panel]]:overflow-auto"
      >
        <template #tab-label="{ tab }">{{ __(tab.label) }}</template>
        <template #tab-suffix="{ tab, active }">
          <Badge
            :class="[active ? 'bg-surface-gray-10' : 'bg-gray-600']"
            variant="solid"
            theme="gray"
            size="sm"
          >
            {{ tab.count }}
          </Badge>
        </template>
        <template #tab-panel="{ tab }">
          <SubscribedClientsList
            v-if="tab.value === 'subscribed-clients'"
            :subscriptions="subscriptions"
          />
          <NavHistoryList
            v-else-if="tab.value === 'nav-history'"
            :product="productId"
            :currency="product.doc.currency"
            :history="navHistory"
            @changed="onNavChanged"
          />
        </template>
      </Tabs>
    </div>
  </div>
  <ErrorPage
    v-else-if="error"
    :errorTitle="__('Product not found')"
    :errorMessage="
      __('It may have been renamed or deleted, or you may not have access.')
    "
  />
</template>
<script setup>
import ErrorPage from '@/components/ErrorPage.vue'
import DealsIcon from '@/components/Icons/DealsIcon.vue'
import LayoutHeader from '@/components/LayoutHeader.vue'
import Resizer from '@/components/Resizer.vue'
import SidePanelLayout from '@/components/SidePanelLayout.vue'
import SubscribedClientsList from '@/components/Products/SubscribedClientsList.vue'
import NavHistoryList from '@/components/Products/NavHistoryList.vue'
import LucideTrendingUp from '~icons/lucide/trending-up'
import { useDocument } from '@/data/document'
import { formatCurrency } from '@/utils/numberFormat'
import { getSettings } from '@/stores/settings'
import LucidePackage from '~icons/lucide/package'
import {
  Badge,
  Breadcrumbs,
  Tabs,
  Tooltip,
  createResource,
  usePageMeta,
} from 'frappe-ui'
import { computed, ref } from 'vue'

const props = defineProps({
  productId: { type: String, required: true },
})

const { brand } = getSettings()
const { document: product, error } = useDocument(
  'Investment Product',
  props.productId,
)

const breadcrumbs = computed(() => [
  { label: __('Products'), route: { name: 'Products' } },
  {
    label: props.productId,
    route: { name: 'Product', params: { productId: props.productId } },
  },
])

usePageMeta(() => ({ title: props.productId, icon: brand.favicon }))

const sections = createResource({
  url: 'crm.fcrm.doctype.crm_fields_layout.crm_fields_layout.get_sidepanel_sections',
  cache: ['sidePanelSections', 'Investment Product'],
  params: { doctype: 'Investment Product' },
  auto: true,
})

const subscriptions = createResource({
  url: 'ajyad_investment.products.get_subscribed_clients',
  params: { product: props.productId },
  cache: ['productSubscriptions', props.productId],
  auto: true,
})

const activeTab = ref('subscribed-clients')
const tabs = [
  {
    value: 'subscribed-clients',
    label: 'Clients Subscribed',
    iconLeft: DealsIcon,
    count: computed(() => subscriptions.data?.length ?? 0),
  },
  {
    value: 'nav-history',
    label: 'NAV History',
    iconLeft: LucideTrendingUp,
    count: computed(() => navHistory.data?.length ?? 0),
  },
]

const navHistory = createResource({
  url: 'ajyad_investment.products.get_nav_history',
  params: { product: props.productId },
  cache: ['productNavHistory', props.productId],
  auto: true,
})

function onNavChanged() {
  navHistory.reload()
  product.reload() // the side panel's latest NAV
}

// The page's headline figures, over every subscription listed in Clients Subscribed.
const stats = computed(() => {
  const rows = subscriptions.data || []
  const currency = product.doc?.currency || rows[0]?.currency
  const sum = (key) => rows.reduce((total, row) => total + (row[key] || 0), 0)
  const money = (value) => ({
    value: `${currency || ''} ${compact(value)}`.trim(),
    exact: formatCurrency(value, '', currency),
  })
  const subscribers = new Set(rows.map((row) => row.client)).size
  return [
    {
      label: __('Subscribers'),
      value: subscribers.toLocaleString(),
      exact: __('{0} clients', [subscribers]),
    },
    { label: __('Total commitment'), ...money(sum('commitment_amount')) },
    { label: __('Funds received'), ...money(sum('funds_received')) },
  ]
})

function compact(value) {
  return new Intl.NumberFormat(undefined, {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(value)
}

function openInDesk() {
  window.location.href = `/app/investment-product/${encodeURIComponent(props.productId)}`
}

function statusTheme(status) {
  return { Open: 'green', Closed: 'gray', Matured: 'blue' }[status] || 'gray'
}
</script>
