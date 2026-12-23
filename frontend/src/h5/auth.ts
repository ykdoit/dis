import { reactive } from 'vue'
import { api, getToken, setToken, type PublicProfile } from '../api/client'

export const h5Auth = reactive<{
  profile: PublicProfile | null
  loading: boolean
  ready: boolean
}>({
  profile: null,
  loading: false,
  ready: false,
})

export function isLoggedIn(): boolean {
  return !!getToken()
}

export async function loadProfile(force = false): Promise<PublicProfile | null> {
  if (!getToken()) {
    h5Auth.profile = null
    h5Auth.ready = true
    return null
  }
  if (!force && h5Auth.ready && h5Auth.profile) return h5Auth.profile
  h5Auth.loading = true
  try {
    h5Auth.profile = await api.profile()
    h5Auth.ready = true
    return h5Auth.profile
  } catch {
    setToken('')
    h5Auth.profile = null
    h5Auth.ready = true
    return null
  } finally {
    h5Auth.loading = false
  }
}

export function setH5Token(token: string) {
  setToken(token)
  h5Auth.profile = null
  h5Auth.ready = false
}

export function clearH5Session() {
  setToken('')
  h5Auth.profile = null
  h5Auth.ready = true
}
