<template>
  <!-- Ajyad Capital: every investment product (ajyad_investment app). -->
  <LayoutHeader>
    <template #left-header>
      <ViewBreadcrumbs v-model="viewControls" routeName="Products" />
    </template>
    <template #right-header>
      <Button
        variant="solid"
        :label="__('Create')"
        iconLeft="lucide-plus"
        @click="createProduct"
      />
    </template>
  </LayoutHeader>
  <ViewControls
    ref="viewControls"
    v-model="products"
    v-model:loadMore="loadMore"
    v-model:resizeColumn="triggerResize"
    v-model:updatedPageCount="updatedPageCount"
    doctype="Investment Product"
  />
  <ProductsListView
    v-if="products.data && rows.length"
    v-model="products.data.page_length_count"
    :rows="rows"
    :columns="columns"
    :options="{
      showTooltip: false,
      resizeColumn: true,
      rowCount: products.data.row_count,
      totalCount: products.data.total_count,
    }"
    @loadMore="() => loadMore++"
    @columnWidthUpdated="() => triggerResize++"
    @updatePageCount="(count) => (updatedPageCount = count)"
    @applyFilter="(data) => viewControls.applyFilter(data)"
  />
  <div
    v-else-if="products.data && !rows.length"
    class="flex h-full flex-col items-center justify-center gap-3 text-xl-medium text-ink-gray-5"
  >
    <LucidePackage class="h-10 w-10" />
    <span>{{
      Object.keys(products.params?.filters || {}).length
        ? __('No products match these filters')
        : __('No products yet')
    }}</span>
  </div>
</template>
<script setup>
import LayoutHeader from '@/components/LayoutHeader.vue'
import ProductsListView from '@/components/ListViews/ProductsListView.vue'
import ViewBreadcrumbs from '@/components/ViewBreadcrumbs.vue'
import ViewControls from '@/components/ViewControls.vue'
import { timestampCell } from '@/composables/useTimelinePreferences'
import { getMeta } from '@/stores/meta'
import { formatDate } from '@/utils'
import LucidePackage from '~icons/lucide/package'
import { computed, ref } from 'vue'

const { getFormattedPercent, getFormattedFloat, getFormattedCurrency } =
  getMeta('Investment Product')

// products data is loaded in the ViewControls component
const products = ref({})
const loadMore = ref(1)
const triggerResize = ref(1)
const updatedPageCount = ref(20)
const viewControls = ref(null)

function createProduct() {
  window.location.href = '/app/investment-product/new'
}

const rows = computed(() => {
  const data = products.value?.data
  if (!data?.data || !['list', 'group_by'].includes(data.view_type)) return []
  return data.data.map((product) => {
    const row = {}
    data.rows.forEach((key) => {
      row[key] = product[key]
      const type = data.columns?.find((c) => (c.key || c.value) == key)?.type
      if (
        ['Date', 'Datetime'].includes(type) &&
        !['modified', 'creation'].includes(key)
      )
        row[key] = formatDate(product[key], '', true, type == 'Datetime')
      if (type == 'Currency') row[key] = getFormattedCurrency(key, product)
      if (type == 'Float') row[key] = getFormattedFloat(key, product)
      if (type == 'Percent') row[key] = getFormattedPercent(key, product)
      if (['modified', 'creation'].includes(key))
        row[key] = timestampCell(product[key])
    })
    return row
  })
})

const columns = computed(() => {
  const _columns = products.value?.data?.columns || []
  return _columns.map((col, index) =>
    index === _columns.length - 1 ? { ...col, align: 'right' } : col,
  )
})
</script>
