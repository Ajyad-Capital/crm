<template>
  <div class="flex h-full flex-col">
    <div
      v-if="summary.loading && !summary.fetched"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-2xl-medium text-ink-gray-4"
    >
      <LoadingIndicator class="h-6 w-6" />
      <span>{{ __('Loading...') }}</span>
    </div>
    <EmptyState
      v-else-if="!rows.length"
      name="Related Parties"
      :title="__('No related parties yet')"
      :description="
        __(
          'Add the directors, shareholders, UBOs and signatories of this client.',
        )
      "
      icon="users"
      top="30%"
    />
    <div v-else class="flex flex-col px-3 pb-3 sm:px-10 sm:pb-5">
      <div v-for="(party, i) in rows" :key="party.name">
        <a
          :href="`/app/related-party/${encodeURIComponent(party.name)}`"
          target="_blank"
          rel="noopener noreferrer"
          class="group -mx-3 flex cursor-pointer items-center gap-4 rounded-4 px-3 py-3 duration-300 ease-in-out hover:bg-surface-gray-1"
        >
          <div class="flex min-w-0 flex-1 flex-col gap-2 truncate text-base">
            <div class="flex items-center gap-2">
              <span class="truncate font-medium text-ink-gray-9">
                {{ party.contact_name || party.contact }}
              </span>
              <Badge
                v-for="role in party.roles"
                :key="role"
                :label="role"
                theme="gray"
                variant="subtle"
                size="sm"
              />
              <ArrowUpRightIcon
                class="h-4 w-4 shrink-0 text-ink-gray-4 opacity-0 duration-200 group-hover:opacity-100"
              />
            </div>
            <div
              v-if="details(party).length"
              class="flex items-center gap-2 text-ink-gray-6"
            >
              <template v-for="(detail, j) in details(party)" :key="j">
                <span v-if="j" class="text-ink-gray-4">·</span>
                <span>{{ detail }}</span>
              </template>
            </div>
          </div>
        </a>
        <div
          v-if="i < rows.length - 1"
          class="h-px border-t border-outline-elevation-2"
        />
      </div>
    </div>
  </div>
</template>
<script setup>
// Ajyad Capital: the related parties of an investment client (ajyad_investment app).
import EmptyState from '@/components/ListViews/EmptyState.vue'
import ArrowUpRightIcon from '@/components/Icons/ArrowUpRightIcon.vue'
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import { RELATED_PARTY_ADDED } from '@/components/Activities/addRelatedParty'
import { Badge, createResource } from 'frappe-ui'
import { computed, onBeforeUnmount, onMounted } from 'vue'

const props = defineProps({
  deal: { type: String, required: true },
})

const summary = createResource({
  url: 'ajyad_investment.client_summary.client_summary',
  params: { client: props.deal },
  auto: true,
})

const rows = computed(() => summary.data?.related_parties || [])

function details(party) {
  const out = []
  if (party.ownership_percent) {
    out.push(__('{0}% ownership', [party.ownership_percent]))
  }
  if (party.signing_authority) {
    out.push(__('{0} signing authority', [party.signing_authority]))
  }
  return out
}

// Refresh after the Add Related Party form saves, and when coming back from editing in Desk.
function onVisible() {
  if (document.visibilityState === 'visible') summary.reload()
}
function onAdded(event) {
  if (event.detail?.client === props.deal) summary.reload()
}
onMounted(() => {
  document.addEventListener('visibilitychange', onVisible)
  window.addEventListener(RELATED_PARTY_ADDED, onAdded)
})
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', onVisible)
  window.removeEventListener(RELATED_PARTY_ADDED, onAdded)
})
</script>
