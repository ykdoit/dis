<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../../api/client'
import { toast } from '../../composables/useToast'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    modelValue: string[]
    scene?: string
    max?: number
    disabled?: boolean
  }>(),
  { scene: 'place', max: 6 },
)

const emit = defineEmits<{ (e: 'update:modelValue', value: string[]): void }>()

const inputRef = ref<HTMLInputElement | null>(null)
const uploading = ref(false)
const error = ref('')

function pick() {
  if (props.disabled || uploading.value) return
  if (props.modelValue.length >= props.max) {
    error.value = `最多上传 ${props.max} 张图片`
    return
  }
  inputRef.value?.click()
}

function remove(index: number) {
  const next = [...props.modelValue]
  next.splice(index, 1)
  emit('update:modelValue', next)
}

async function onChange(event: Event) {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  if (!files.length) return
  error.value = ''
  const remaining = props.max - props.modelValue.length
  if (remaining <= 0) {
    error.value = `最多上传 ${props.max} 张图片`
    return
  }
  const queue = files.slice(0, remaining)
  uploading.value = true
  const uploadedUrls: string[] = []
  try {
    for (const file of queue) {
      const isImage = (file.type || '').startsWith('image/') || /\.(jpe?g|png|gif|webp)$/i.test(file.name)
      if (!isImage) {
        error.value = `「${file.name}」不是受支持的图片格式`
        continue
      }
      if (file.size > 20 * 1024 * 1024) {
        error.value = `「${file.name}」超过 20MB 限制`
        continue
      }
      const uploaded = await api.uploadFile(file, props.scene)
      uploadedUrls.push(uploaded.url)
    }
    if (uploadedUrls.length) {
      emit('update:modelValue', [...props.modelValue, ...uploadedUrls])
      toast.success(`已上传 ${uploadedUrls.length} 张图片`)
    }
    if (error.value) toast.error(error.value)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    toast.error(error.value)
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <div class="img-list-upload">
    <div class="img-list">
      <div v-for="(url, index) in modelValue" :key="`${url}-${index}`" class="img-list__item">
        <img :src="url" alt="场所图片预览" />
        <button
          type="button"
          class="img-list__remove"
          :disabled="disabled || uploading"
          aria-label="删除图片"
          @click="remove(index)"
        >
          <UiIcon name="close" :size="12" />
        </button>
      </div>
      <button
        v-if="modelValue.length < max"
        type="button"
        class="img-list__add"
        :disabled="disabled || uploading"
        @click="pick"
      >
        <UiIcon :name="uploading ? 'refresh' : 'plus'" :size="18" />
        <span>{{ uploading ? '上传中…' : '上传图片' }}</span>
      </button>
      <input
        ref="inputRef"
        class="img-list__file"
        type="file"
        accept="image/png,image/jpeg,image/gif,image/webp"
        multiple
        :disabled="disabled || uploading"
        @change="onChange"
      />
    </div>
    <span v-if="error" class="img-list__error">{{ error }}</span>
  </div>
</template>

<style scoped>
.img-list-upload {
  display: grid;
  gap: 6px;
}
.img-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
  gap: 8px;
}
.img-list__item {
  position: relative;
  aspect-ratio: 4 / 3;
  overflow: hidden;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.img-list__item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.img-list__remove {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 50%;
  background: rgba(15, 23, 42, 0.66);
  color: #fff;
  cursor: pointer;
}
.img-list__remove:hover {
  background: var(--c-danger);
}
.img-list__add {
  aspect-ratio: 4 / 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px dashed var(--c-border-strong);
  border-radius: 10px;
  background: var(--c-panel-2);
  color: var(--c-text-2);
  font-family: inherit;
  font-size: 11.5px;
  cursor: pointer;
  transition: border-color var(--t-fast), color var(--t-fast), background var(--t-fast);
}
.img-list__add:hover:not(:disabled) {
  border-color: var(--c-primary);
  background: var(--c-primary-weak);
  color: var(--c-primary);
}
.img-list__add:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.img-list__file {
  display: none;
}
.img-list__error {
  color: var(--c-danger);
  font-size: 12px;
}
</style>
