import { expect, test } from 'claude-code/testing'

const BAND = {
  plugin: 'usage-dock',
  component: 'AbovePrompt',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 10,
    bodyColumns: 160,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

const REQUESTS: [number, number, number, number][] = [
  // [index, read, written, fresh]
  [0, 0, 20000, 10], // session's first prompt: cold
  [1, 20000, 500, 10], // tool loop step
  [0, 20500, 300, 10], // 2nd prompt: hit
  [0, 1000, 180000, 10], // 3rd prompt: miss (cache expired)
]

test('cache hit rate, last prompt and history', async ($, on) => {
  on('session.usage', () => ({
    value: { startedAt: 0, context: { window: 200000, tokens: 50000, percent: 25 }, rateLimits: [] },
  }))
  on('clock.every', () => ({ deny: 'test' }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  let n = 0
  on('turn.step', async function* (_, e) {
    const [, read, written, fresh] = REQUESTS[n++]!
    return {
      turnId: e.turnId, index: e.index, answer: '', toolUses: [], stopReason: 'end_turn',
      usage: { model: 'm', input_tokens: fresh, output_tokens: 5, cache_read_input_tokens: read, cache_creation_input_tokens: written },
    }
  })

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  const step = async (index: number) => {
    for await (const _ of $.turn.step({ turnId: 't', index, model: 'm', messageCount: 1 })) void _
  }
  await step(0)
  // a subagent's request (huge, all cache read) is ignored
  REQUESTS.splice(1, 0, [0, 900000, 0, 0])
  for await (const _ of $.turn.step({ turnId: 's', index: 0, model: 'm', messageCount: 1, agentId: 'a1' })) void _
  for (const [index] of REQUESTS.slice(2)) await step(index)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join(' | ')
    expect(texts).toMatch(/cache 17%/)
    expect(texts).not.toMatch(/last|gap|rewritten/)
    // 2 prompts counted (first excluded): one place still empty, then hit, miss
    expect(texts).toMatch(/·[ |]*●[ |]*●/)
    await ui.unmount()
  }
})
