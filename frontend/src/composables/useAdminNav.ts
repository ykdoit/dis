import { computed, inject, provide, ref, type WritableComputedRef } from 'vue'

export interface AdminNav {
  activeSub: WritableComputedRef<string>
}

const ADMIN_NAV_KEY = 'adminNav'

export function provideAdminNav(activeSub: WritableComputedRef<string>) {
  const nav: AdminNav = { activeSub }
  provide(ADMIN_NAV_KEY, nav)
  return nav
}

export function useAdminNav(): AdminNav {
  const fallback = ref('')
  return inject<AdminNav>(ADMIN_NAV_KEY, {
    activeSub: computed({
      get: () => fallback.value,
      set: (value: string) => { fallback.value = value },
    }),
  })
}
