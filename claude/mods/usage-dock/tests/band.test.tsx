import { expect, test } from 'claude-code/testing'

const BAND = {
  plugin: 'usage-dock',
  component: 'AbovePrompt',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 10,
    bodyColumns: 120,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

test('band shows usage bars', async ($, on) => {
  on('session.usage', () => ({
    value: {
      startedAt: 0,
      context: { window: 200000, tokens: 116000, percent: 58 },
      rateLimits: [{ kind: 'five_hour', percentUsed: 92 }],
      cost: { usd: 4.12 },
    },
  }))
  let ticks = 0
  on('clock.every', () => (ticks++ < 2 ? { value: undefined } : { deny: 'test over' }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect((await ui.find({ type: 'Text', text: /58%/ }))?.text).toContain('58%')
    expect((await ui.find({ type: 'Text', text: /92%/ }))?.text).toContain('5h')
    await ui.unmount()
  }
})
