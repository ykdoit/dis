<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { api } from '../api/client'

const props = defineProps<{ modelValue: string; placeholder?: string }>()
const emit = defineEmits<{ (e: 'update:modelValue', value: string): void }>()

const textarea = ref<HTMLTextAreaElement | null>(null)
const uploading = ref(false)
const uploadError = ref('')

const preview = computed(() => sanitize(props.modelValue || ''))

function sanitize(html: string): string {
  if (!html) return ''
  if (typeof DOMParser === 'undefined') return html.replace(/<[^>]+>/g, '')
  const doc = new DOMParser().parseFromString(html, 'text/html')
  doc.querySelectorAll('script,style,iframe,object,embed,link,meta,form').forEach((node) => node.remove())
  doc.querySelectorAll('*').forEach((el) => {
    Array.from(el.attributes).forEach((attr) => {
      const name = attr.name.toLowerCase()
      const value = attr.value.trim().toLowerCase()
      if (name.startsWith('on')) el.removeAttribute(attr.name)
      if ((name === 'href' || name === 'src') && /^(javascript:|data:text\/html)/.test(value)) {
        el.removeAttribute(attr.name)
      }
    })
  })
  return doc.body.innerHTML
}

function update(value: string) {
  emit('update:modelValue', value)
}

function wrap(prefix: string, suffix = prefix) {
  const el = textarea.value
  const value = props.modelValue || ''
  const start = el?.selectionStart ?? value.length
  const end = el?.selectionEnd ?? value.length
  const selected = value.slice(start, end) || '文本'
  const next = value.slice(0, start) + prefix + selected + suffix + value.slice(end)
  update(next)
  nextTick(() => {
    if (!el) return
    el.focus()
    el.setSelectionRange(start + prefix.length, start + prefix.length + selected.length)
  })
}

function insertBlock(block: string) {
  const el = textarea.value
  const value = props.modelValue || ''
  const start = el?.selectionStart ?? value.length
  const next = value.slice(0, start) + block + value.slice(start)
  update(next)
  nextTick(() => {
    if (!el) return
    el.focus()
    el.setSelectionRange(start + block.length, start + block.length)
  })
}

async function onUploadImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploading.value = true
  uploadError.value = ''
  try {
    const uploaded = await api.uploadFile(file, 'content')
    insertBlock(`<p><img src="${uploaded.url}" alt="${escapeAttr(uploaded.filename)}" /></p>`)
  } catch (e) {
    uploadError.value = e instanceof Error ? e.message : String(e)
  } finally {
    uploading.value = false
    input.value = ''
  }
}

function escapeAttr(value: string): string {
  return value.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')
}
</script>

<template>
  <div class="rte">
    <div class="toolbar">
      <button type="button" @click="wrap('<strong>', '</strong>')"><strong>B</strong></button>
      <button type="button" @click="wrap('<em>', '</em>')"><em>I</em></button>
      <button type="button" @click="wrap('<p>', '</p>')">段落</button>
      <button type="button" @click="wrap('<h2>', '</h2>')">标题</button>
      <button type="button" @click="insertBlock('<ul>\n  <li>条目</li>\n</ul>\n')">列表</button>
      <button type="button" @click="insertBlock(`<p><a href='https://' target='_blank'>链接文字</a></p>`)">链接</button>
      <label class="upload-btn">
        {{ uploading ? '上传中...' : '上传图片' }}
        <input type="file" accept="image/*" :disabled="uploading" @change="onUploadImage" />
      </label>
      <span v-if="uploadError" class="upload-error">{{ uploadError }}</span>
    </div>
    <div class="rte-body">
      <div class="rte-input">
        <textarea
          ref="textarea"
          :value="modelValue"
          :placeholder="placeholder || '支持 HTML 富文本内容'"
          rows="12"
          @input="update(($event.target as HTMLTextAreaElement).value)"
        />
        <small>HTML 源码模式，右侧实时预览；支持小节标题、列表、链接与已上传图片。</small>
      </div>
      <div class="rte-preview">
        <div class="preview-label">预览</div>
        <div v-if="preview" class="preview-content" v-html="preview" />
        <p v-else class="preview-empty">暂无内容</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.rte { overflow: hidden; border: 1px solid var(--c-border-strong); border-radius: var(--radius); background: var(--c-panel); }
.toolbar { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 9px 10px; background: var(--c-panel-2); border-bottom: 1px solid var(--c-border); }
.toolbar button, .upload-btn { padding: 5px 10px; border: 1px solid var(--c-border-strong); border-radius: 6px; background: var(--c-field); color: var(--c-text-2); font-size: 12px; cursor: pointer; transition: color var(--t-fast), border-color var(--t-fast), background var(--t-fast); }
.toolbar button:hover, .upload-btn:hover { color: var(--c-text); border-color: var(--c-primary); background: var(--c-primary-weak); }
.upload-btn input { display: none; }
.upload-error { color: #cb2634; font-size: 12px; }
.rte-body { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0; }
.rte-input { display: grid; gap: 6px; padding: 10px; border-right: 1px solid var(--c-border); }
.rte-input textarea { width: 100%; box-sizing: border-box; border: 1px solid var(--c-border-strong); border-radius: var(--radius-sm); padding: 9px; font-family: var(--font-mono); font-size: 13px; resize: vertical; }
.rte-input small { color: var(--c-text-2); font-size: 12px; }
.rte-preview { padding: 10px 14px; overflow: auto; max-height: 360px; background: var(--c-panel-2); }
.preview-label { margin-bottom: 6px; color: var(--c-text-3); font-size: 12px; }
.preview-content :deep(img) { max-width: 100%; height: auto; }
.preview-content :deep(h2) { font-size: 18px; margin: 10px 0 6px; }
.preview-empty { color: var(--c-text-3); font-size: 13px; }
@media (max-width: 900px) { .rte-body { grid-template-columns: 1fr; } .rte-input { border-right: none; border-bottom: 1px solid var(--c-border); } }
</style>
