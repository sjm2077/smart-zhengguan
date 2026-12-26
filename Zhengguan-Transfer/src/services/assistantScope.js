import { shallowRef } from 'vue'

// Only the two supported aggregate filters may leave the current view.
export const pageScope = shallowRef({})
export function publishScope(vm, filters) {
  const { grade, major } = filters
  pageScope.value = {
    path: vm.$route.path,
    grade: grade === '全部年级' ? '' : grade || '',
    major: major === '全部专业' ? '' : major || '',
  }
}
