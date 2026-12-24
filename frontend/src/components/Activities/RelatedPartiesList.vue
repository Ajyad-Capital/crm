<template>
  <div class="flex h-full min-h-0 flex-col">
    <div
      class="flex shrink-0 items-center justify-between py-3 text-lg-medium sm:pb-4 sm:pt-8"
    >
      <div class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">
        {{ __('Related Parties') }}
        <Badge
          v-if="document.isDirty"
          class="ml-3"
          :label="__('Not Saved')"
          theme="amber"
        />
      </div>
      <Button
        :label="__('Save')"
        :disabled="!document.isDirty"
        variant="solid"
        :loading="document.save.loading"
        @click="save"
      />
    </div>
    <p class="mb-4 text-base text-ink-gray-6">
      {{ __('The people who sign on behalf of this client.') }}
    </p>
    <div
      v-if="document.get.loading || !tabs"
      class="flex flex-1 flex-col items-center justify-center gap-3 text-2xl-medium text-ink-gray-6"
    >
      <LoadingIndicator class="h-6 w-6" />
      <span>{{ __('Loading...') }}</span>
    </div>
    <div v-else class="pb-8">
      <FieldLayout
        :tabs="tabs"
        :data="document.doc"
        :doctype="doctype"
        :docname="deal"
      />
    </div>
  </div>
</template>
<script setup>
// Ajyad Capital: the related parties of an investment client (ajyad_investment app) — the
// contacts who sign on its behalf, edited as the client's Related Parties table.
import FieldLayout from '@/components/FieldLayout/FieldLayout.vue'
import LoadingIndicator from '@/components/Icons/LoadingIndicator.vue'
import { useDocument } from '@/data/document'
import { getMeta } from '@/stores/meta'
import { Badge } from 'frappe-ui'
import { computed } from 'vue'

const props = defineProps({
  deal: { type: String, required: true },
})

const doctype = 'CRM Deal'
const { document } = useDocument(doctype, props.deal)
const { getFields } = getMeta(doctype)

const tabs = computed(() => {
  const field = getFields({ restrictNoValueFields: false })?.find(
    (f) => f.fieldname === 'related_parties',
  )
  if (!field) return null
  return [
    {
      name: 'related_parties_tab',
      sections: [
        {
          name: 'related_parties_section',
          columns: [{ name: 'related_parties_column', fields: [field] }],
        },
      ],
    },
  ]
})

function save() {
  if (document.isDirty) document.save.submit()
}
</script>
