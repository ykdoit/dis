<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../../api/client'
import { toast } from '../../composables/useToast'
import UiButton from './UiButton.vue'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    scene?: string
    placeholder?: string
    shape?: 'wide' | 'square'
    disabled?: boolean
  }>(),
  { scene: 'cover', placeholder: '图片 URL，也可点击上方上传本地图片', shape: 'wide' },
)

const emit = defineEmits<{ (e: 'update:modelValue', value: string): void }>()

const inputRef = ref<HTMLInputElement | null>(null)
const uploading = ref(false)
const error = ref('')

function pick() {
  if (props.disabled || uploading.value) return
  inputRef.value?.click()
}

function clear() {
  emit('update:modelValue', '')
  error.value = ''
}

async function uploadFile(file?: File | null) {
  if (!file) return
  error.value = ''
  const isImage = (file.type || '').startsWith('image/') || /\.(jpe?g|png|gif|webp)$/i.test(file.name)
  if (!isImage) {
    error.value = '请选择图片文件（JPG / PNG / GIF / WebP）'
    toast.error(error.value)
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    error.value = '图片大小不能超过 20MB'
    toast.error(error.value)
    return
  }
  uploading.value = true
  try {
    const uploaded = await api.uploadFile(file, props.scene)
    emit('update:modelValue', uploaded.url)
    toast.success(`图片「${uploaded.filename}」已上传`)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    toast.error(error.value)
  } finally {
    uploading.value = false
  }
}

function onChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  uploadFile(file)
}

function onDrop(event: DragEvent) {
  if (props.disabled || uploading.value) return
  const file = event.dataTransfer?.files?.[0]
  if (file) uploadFile(file)
}
</script>

<template>
  <div class="img-upload">
    <div
      class="img-upload__preview"
      :class="{ 'img-upload__preview--square': shape === 'square' }"
      role="button"
      tabindex="0"
      :aria-label="modelValue ? '更换图片' : '上传图片'"
      @click="pick"
      @keydown.enter.prevent="pick"
      @dragover.prevent
      @drop.prevent="onDrop"
    >
      <img v-if="modelValue" :src="modelValue" alt="图片预览" />
      <div v-else class="img-upload__empty">
        <UiIcon name="upload" :size="22" />
        <span>点击或拖拽上传本地图片</span>
        <small>支持 JPG / PNG / GIF / WebP，≤ 20MB</small>
      </div>
      <div v-if="uploading" class="img-upload__mask">
        <span class="ui-btn__spinner" aria-hidden="true" />上传中…
      </div>
    </div>
    <div class="img-upload__bar">
      <UiButton size="sm" icon="upload" :loading="uploading" :disabled="disabled" @click="pick">
        上传本地图片
      </UiButton>
      <UiButton v-if="modelValue" size="sm" variant="ghost" icon="close" :disabled="disabled || uploading" @click="clear">
        清除
      </UiButton>
      <input
        ref="inputRef"
        class="img-upload__file"
        type="file"
        accept="image/png,image/jpeg,image/gif,image/webp"
        :disabled="disabled || uploading"
        @change="onChange"
      />
    </div>
    <input
      class="ui-input img-upload__url"
      :value="modelValue"
      :placeholder="placeholder"
      :disabled="disabled"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />
    <span v-if="error" class="img-upload__error">{{ error }}</span>
  </div>
</template>

<style scoped>
.img-upload {
  display: grid;
  gap: 8px;
  min-width: 0;
}
.img-upload__preview {
  position: relative;
  width: 100%;
  max-width: 520px;
  aspect-ratio: 16 / 9;
  min-height: 96px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px dashed var(--c-border-strong);
  border-radius: 10px;
  background: var(--c-panel-2);
  cursor: pointer;
  transition: border-color var(--t-fast), background var(--t-fast);
}
.img-upload__preview:hover {
  border-color: var(--c-primary);
  background: var(--c-primary-weak);
}
.img-upload__preview--square {
  width: 96px;
  height: 96px;
  min-height: 0;
  aspect-ratio: auto;
  border-radius: 12px;
}
.img-upload__preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.img-upload__empty {
  display: grid;
  justify-items: center;
  gap: 4px;
  padding: 10px;
  color: var(--c-text-3);
  font-size: 12px;
  line-height: 1.4;
  text-align: center;
}
.img-upload__empty small {
  font-size: 11px;
}
.img-upload__mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: rgba(255, 255, 255, 0.84);
  color: var(--c-primary);
  font-size: 12.5px;
  font-weight: 600;
}
.img-upload__bar {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.img-upload__file {
  display: none;
}
.img-upload__url {
  min-height: 36px;
  font-size: 12.5px;
}
.img-upload__error {
  color: var(--c-danger);
  font-size: 12px;
}
</style>
