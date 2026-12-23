import { reactive } from 'vue'

export interface H5Route {
  name: string
  params: Record<string, string>
  query: Record<string, string>
  path: string
  fullPath: string
}

export type QueryInput = Record<string, string | number | boolean | null | undefined>

function parseHash(raw: string): H5Route {
  const cleaned = (raw || '').replace(/^#/, '').replace(/^\/+/, '')
  const [pathPart, queryPart] = cleaned.split('?')
  const segments = (pathPart || '').split('/').filter(Boolean)
  const query: Record<string, string> = {}
  new URLSearchParams(queryPart || '').forEach((value, key) => {
    query[key] = value
  })

  let name = 'home'
  let params: Record<string, string> = {}
  const head = segments[0]

  if (head === 'public') {
    name = 'home'
  } else if (head === 'contents') {
    if (segments[1]) {
      name = 'content-detail'
      params = { id: segments[1] }
    } else {
      name = 'contents'
    }
  } else if (head === 'cases') {
    if (segments[1]) {
      name = 'content-detail'
      params = { id: segments[1], from: 'cases' }
    } else {
      name = 'cases'
    }
  } else if (head === 'guides') {
    if (segments[1]) {
      name = 'guide-detail'
      params = { id: segments[1] }
    } else {
      name = 'guides'
    }
  } else if (head === 'supplies') {
    name = 'supplies'
  } else if (head === 'places') {
    if (segments[1]) {
      name = 'place-detail'
      params = { id: segments[1] }
    } else {
      name = 'places'
    }
  } else if (head === 'quiz') {
    if (segments[1] === 'records') {
      name = 'quiz-records'
    } else if (segments[1]) {
      name = 'quiz-play'
      params = { id: segments[1] }
    } else {
      name = 'quiz'
    }
  } else if (head === 'news') {
    name = 'news'
  } else if (head === 'activities') {
    if (segments[1]) {
      name = 'activity-detail'
      params = { id: segments[1] }
    } else {
      name = 'activities'
    }
  } else if (head === 'profile') {
    if (segments[1] === 'edit') {
      name = 'profile-edit'
    } else if (segments[1] === 'learning') {
      name = 'learning-records'
    } else {
      name = 'profile'
    }
  } else if (head === 'feedback') {
    name = 'feedback'
  } else if (head === 'home' || !head) {
    name = 'home'
  }

  const path = '/' + (segments.join('/') || 'home')
  const search = queryPart ? `?${queryPart}` : ''
  return { name, params, query, path, fullPath: path + search }
}

export const h5Route = reactive<H5Route>(parseHash(typeof window !== 'undefined' ? window.location.hash : ''))

const backStack: string[] = []
let started = false

function currentFullPath(): string {
  if (typeof window === 'undefined') return '/home'
  return window.location.hash.replace(/^#/, '') || '/home'
}

function sync() {
  Object.assign(h5Route, parseHash(window.location.hash))
}

export function initRouter(): void {
  if (started || typeof window === 'undefined') return
  started = true
  const hash = window.location.hash
  if (!hash || hash === '#' || hash === '#/') {
    window.history.replaceState(null, '', '#/home')
  } else if (hash.startsWith('#/public')) {
    window.history.replaceState(null, '', '#/home')
  }
  sync()
  window.addEventListener('hashchange', () => {
    sync()
    window.scrollTo({ top: 0, behavior: 'auto' })
  })
}

export function buildHash(path: string, query?: QueryInput): string {
  const params = new URLSearchParams()
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === '') continue
      params.set(key, String(value))
    }
  }
  const qs = params.toString()
  const normalized = path.startsWith('/') ? path : `/${path}`
  return `${normalized}${qs ? `?${qs}` : ''}`
}

export function navigate(path: string, query?: QueryInput, options: { replace?: boolean } = {}): void {
  if (typeof window === 'undefined') return
  const hash = buildHash(path, query)
  if (window.location.hash === `#${hash}`) return
  if (options.replace) {
    window.history.replaceState(null, '', `#${hash}`)
    sync()
    window.scrollTo({ top: 0, behavior: 'auto' })
  } else {
    backStack.push(currentFullPath())
    window.location.hash = hash
  }
}

export function goBack(fallback = '/home'): void {
  if (typeof window === 'undefined') return
  const prev = backStack.pop()
  if (prev) {
    window.location.hash = prev
  } else if (window.history.length > 1) {
    window.history.back()
  } else {
    navigate(fallback, undefined, { replace: true })
  }
}
