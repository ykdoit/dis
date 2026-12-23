<script setup lang="ts">
import { computed } from 'vue'
import type { ContentItem } from '../api/client'
import { contentTypeLabel, formatDateTime, statusLabel } from '../utils/admin'
import { renderRichText } from '../utils/sanitize'
import UiButton from './ui/UiButton.vue'
import UiDrawer from './ui/UiDrawer.vue'
import UiIcon from './ui/UiIcon.vue'

const props = defineProps<{
  modelValue: boolean
  content: ContentItem | null
  disasterName?: string
  categoryName?: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', value: boolean): void }>()

const bodyHtml = computed(() => renderRichText(props.content?.body))

const tags = computed(() =>
  (props.content?.tags || []).map((tag) => String(tag).trim()).filter(Boolean),
)

const attachments = computed(() => {
  const raw = props.content?.attachments || []
  return raw
    .map((item) => {
      if (typeof item === 'string') return { id: item, url: item, filename: item, mime_type: '' }
      return {
        id: item.id,
        url: item.url || '',
        filename: item.filename || item.name || item.url || '附件',
        mime_type: item.mime_type || '',
      }
    })
    .filter((item) => !!item.url)
})

const disasterLabel = computed(
  () => props.content?.disaster_name || props.disasterName || '',
)
const categoryLabel = computed(
  () => props.content?.category_name || props.categoryName || '',
)
const isPublished = computed(() => props.content?.status === 'published')
</script>

<template>
  <UiDrawer
    :model-value="modelValue"
    title="H5 内容预览"
    :description="content ? `模拟公众端展示效果：${content.title}` : '选择内容后查看公众端展示效果'"
    size="lg"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="content" class="h5-preview-stage">
      <div class="h5-preview-device">
        <div class="h5-preview-device__bar">
          <span class="h5-preview-device__dot" />
          <span>H5 公众端 · 内容详情预览</span>
          <span class="h5-preview-device__time">9:41</span>
        </div>
        <div class="h5-preview-screen">
          <div class="h5-preview-topbar">
            <span class="h5-preview-back"><UiIcon name="arrow-left" :size="15" />{{ content.content_type === 'case' ? '返回历史案例' : '返回科普列表' }}</span>
            <span v-if="!isPublished" class="h5-preview-draft">{{ statusLabel(content.status) }} · 仅预览</span>
          </div>

          <article class="h5-preview-article">
            <img
              v-if="content.cover_url"
              class="h5-preview-cover"
              :src="content.cover_url"
              :alt="content.title"
            />
            <div v-else class="h5-preview-cover h5-preview-cover--empty">
              <UiIcon name="image" :size="34" :stroke-width="1.4" />
              <span>暂无封面图</span>
            </div>
            <div class="h5-preview-body">
              <div class="h5-preview-badges">
                <span class="h5p-badge is-blue">{{ contentTypeLabel(content.content_type) }}</span>
                <span v-if="disasterLabel" class="h5p-badge is-orange">{{ disasterLabel }}</span>
                <span v-if="categoryLabel" class="h5p-badge is-gray">{{ categoryLabel }}</span>
              </div>
              <h1 class="h5-preview-title">{{ content.title }}</h1>
              <div class="h5-preview-meta">
                <span>{{ formatDateTime(content.published_at || content.created_at) }}</span>
                <i />
                <span>{{ content.view_count ?? 0 }} 浏览</span>
                <template v-if="content.learning_minutes">
                  <i />
                  <span>约 {{ content.learning_minutes }} 分钟</span>
                </template>
              </div>
              <p v-if="content.summary" class="h5-preview-summary">{{ content.summary }}</p>

              <div v-if="bodyHtml" class="h5-preview-rich" v-html="bodyHtml" />
              <div v-else class="h5-preview-empty-body">正文内容为空，提交审核前请补充内容。</div>

              <div v-if="tags.length" class="h5-preview-tags">
                <span v-for="tag in tags" :key="tag"># {{ tag }}</span>
              </div>

              <div v-if="attachments.length" class="h5-preview-attachments">
                <div class="h5-preview-section-label">相关附件</div>
                <div v-for="(file, index) in attachments" :key="file.id || index" class="h5-preview-attachment">
                  <UiIcon name="file" :size="15" />
                  <span>{{ file.filename }}</span>
                  <UiIcon name="download" :size="14" />
                </div>
              </div>

              <div class="h5-preview-note">— 预览效果仅供审核参考，以公众端实际发布页面为准 —</div>
            </div>
          </article>
        </div>
      </div>
    </div>

    <template #footer>
      <span class="h5-preview-footer-tip">当前内容状态：{{ content ? statusLabel(content.status) : '-' }}</span>
      <UiButton @click="emit('update:modelValue', false)">关闭预览</UiButton>
    </template>
  </UiDrawer>
</template>

<style scoped>
.h5-preview-stage {
  display: grid;
  justify-items: center;
  padding: 4px 0 12px;
  background:
    radial-gradient(circle at 50% 0, rgba(29, 95, 224, 0.08), transparent 55%),
    var(--c-bg-2);
  border-radius: 16px;
}
.h5-preview-device {
  width: 100%;
  max-width: 430px;
  overflow: hidden;
  border: 1px solid #dbe4f0;
  border-radius: 26px;
  background: #f3f6fb;
  box-shadow: 0 18px 45px rgba(15, 35, 70, 0.16);
}
.h5-preview-device__bar {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 9px 14px;
  border-bottom: 1px solid #e1e9f4;
  background: #ffffff;
  color: #6a7890;
  font-size: 10.5px;
}
.h5-preview-device__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #16a34a;
  box-shadow: 0 0 0 2px rgba(22, 163, 74, 0.14);
}
.h5-preview-device__time {
  margin-left: auto;
  color: #93a0b4;
  font-variant-numeric: tabular-nums;
}
.h5-preview-screen {
  padding: 12px 12px 18px;
  background: #f3f6fb;
}
.h5-preview-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  padding: 0 2px;
}
.h5-preview-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #1d5fe0;
  font-size: 12px;
  font-weight: 550;
}
.h5-preview-draft {
  padding: 2px 7px;
  border-radius: 999px;
  background: #fff3e0;
  color: #b45309;
  font-size: 10px;
  font-weight: 600;
}
.h5-preview-article {
  overflow: hidden;
  border: 1px solid #e4eaf3;
  border-radius: 18px;
  background: #ffffff;
  box-shadow: 0 8px 22px rgba(16, 32, 64, 0.07);
}
.h5-preview-cover {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  background: #e8f1ff;
}
.h5-preview-cover--empty {
  display: grid;
  place-items: center;
  align-content: center;
  gap: 6px;
  color: #93a0b4;
  font-size: 11.5px;
}
.h5-preview-body {
  display: grid;
  gap: 11px;
  padding: 15px 14px 18px;
}
.h5-preview-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.h5p-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 1.5;
}
.h5p-badge.is-blue { background: #eaf1ff; color: #1d5fe0; }
.h5p-badge.is-orange { background: #fff2e8; color: #c2410c; }
.h5p-badge.is-gray { background: #f0f4f9; color: #5a667a; }
.h5-preview-title {
  margin: 0;
  color: #12233d;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.4;
  letter-spacing: -0.01em;
}
.h5-preview-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  color: #8592a6;
  font-size: 11px;
}
.h5-preview-meta i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: #b4bfd0;
}
.h5-preview-summary {
  margin: 0;
  color: #44546d;
  font-size: 12.5px;
  line-height: 1.7;
}
.h5-preview-rich {
  color: #243247;
  font-size: 13.5px;
  line-height: 1.85;
  word-break: break-word;
}
.h5-preview-rich :deep(p) { margin: 0 0 1em; }
.h5-preview-rich :deep(h2),
.h5-preview-rich :deep(h3) {
  margin: 1.1em 0 0.45em;
  color: #12233d;
  line-height: 1.4;
}
.h5-preview-rich :deep(h2) { font-size: 17px; }
.h5-preview-rich :deep(h3) { font-size: 15px; }
.h5-preview-rich :deep(img) {
  max-width: 100%;
  height: auto;
  margin: 6px 0;
  border-radius: 10px;
}
.h5-preview-rich :deep(ul),
.h5-preview-rich :deep(ol) {
  margin: 0 0 1em;
  padding-left: 1.25em;
}
.h5-preview-rich :deep(a) { color: #1d5fe0; }
.h5-preview-rich :deep(blockquote) {
  margin: 0 0 1em;
  padding: 8px 12px;
  border-left: 3px solid #1d5fe0;
  border-radius: 0 10px 10px 0;
  background: #eaf1ff;
  color: #44546d;
}
.h5-preview-rich :deep(table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}
.h5-preview-rich :deep(th),
.h5-preview-rich :deep(td) {
  padding: 6px 8px;
  border: 1px solid #e4eaf3;
  text-align: left;
}
.h5-preview-empty-body {
  padding: 18px 12px;
  border: 1px dashed #d7e1ef;
  border-radius: 12px;
  color: #8592a6;
  font-size: 12px;
  text-align: center;
}
.h5-preview-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.h5-preview-tags span {
  padding: 2px 7px;
  border-radius: 999px;
  background: #f3f6fb;
  color: #5a667a;
  font-size: 10.5px;
}
.h5-preview-attachments {
  display: grid;
  gap: 6px;
}
.h5-preview-section-label {
  color: #5a667a;
  font-size: 11.5px;
  font-weight: 600;
}
.h5-preview-attachment {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 10px;
  border: 1px solid #e4eaf3;
  border-radius: 10px;
  background: #f7f9fc;
  color: #243247;
  font-size: 11.5px;
}
.h5-preview-attachment span {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.h5-preview-note {
  padding-top: 8px;
  border-top: 1px solid #edf1f7;
  color: #9aa6b8;
  font-size: 10.5px;
  text-align: center;
}
.h5-preview-footer-tip {
  margin-right: auto;
  align-self: center;
  color: var(--c-text-3);
  font-size: 12px;
}
</style>
