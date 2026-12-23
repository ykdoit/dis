<script setup lang="ts">
import type { ContentItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import { contentTypeLabel } from '../../utils/admin'

defineProps<{ item: ContentItem }>()
defineEmits<{ (e: 'open'): void }>()
</script>

<template>
  <button type="button" class="h5-content-card" @click="$emit('open')">
    <div class="h5-content-card__cover">
      <img v-if="item.cover_url" :src="item.cover_url" :alt="item.title" loading="lazy" />
      <UiIcon v-else name="book" :size="30" :stroke-width="1.4" />
      <span class="h5-content-card__badge h5-badge is-blue">{{ contentTypeLabel(item.content_type) }}</span>
    </div>
    <div class="h5-content-card__body">
      <h3 class="h5-content-card__title">{{ item.title }}</h3>
      <p v-if="item.summary" class="h5-content-card__summary">{{ item.summary }}</p>
      <div class="h5-content-card__meta">
        <span v-if="item.disaster_name">{{ item.disaster_name }}</span>
        <i v-if="item.disaster_name && item.category_name" class="h5-meta-dot" />
        <span v-if="item.category_name">{{ item.category_name }}</span>
        <span v-if="item.learning_minutes">{{ item.learning_minutes }} 分钟</span>
        <span v-if="item.view_count !== undefined">{{ item.view_count }} 浏览</span>
      </div>
    </div>
  </button>
</template>
