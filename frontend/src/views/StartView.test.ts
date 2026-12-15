import { mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import StartView from './StartView.vue'

it('起動確認画面は図鑑データを要求せず、画面名と状態を伝える', () => {
  const fetch = vi.spyOn(globalThis, 'fetch')
  try {
    const wrapper = mount(StartView)
    expect(wrapper.get('h1').text()).toBe('調合図鑑')
    expect(wrapper.get('[role="status"]').text()).toBe('画面が起動しました')
    expect(wrapper.get('img').attributes('alt')).toBe('')
    expect(fetch).not.toHaveBeenCalled()
    wrapper.unmount()
  } finally {
    fetch.mockRestore()
  }
})
