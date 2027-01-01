import { expect, test } from 'claude-code/testing'

import { ART, WIDTH } from '../hooks/art'
import { ledgeOf } from '../hooks/ledge'
import { stars } from '../hooks/sky'

const WELCOME = {
  plugin: 'space', surface: 'terminal', component: 'Welcome',
  props: { version: '9.9.9', model: 'Opus', plan: 'Max', cwd: '~/x', agent: null, isLive: true },
} as const
const UNDERLAY = { plugin: 'space', surface: 'terminal', component: 'Underlay', props: { columns: 80, rows: 40, isWorking: false, view: {} } } as const

// Starts the session as if tmux said the person's cs theme is `theme`.
async function start($: any, on: any, theme: string) {
  on('process.run', () => ({ value: { exitCode: 0, stdout: theme + '\n', stderr: '' } }))
  on('clock.every', () => ({ deny: 'no timers here' }))
  on('session.start', (_: any, e: any) => ({ cwd: e.cwd }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
}

for (const theme of ['xmas', '']) {
  test(`nothing shows when the theme is "${theme}"`, async ($, on) => {
    await start($, on, theme)
    const ui = await $.ui.mount(UNDERLAY)
    expect(await ui.find({ key: 'sky' })).toBeUndefined()
    await ui.unmount()
  })
}

test('welcome keeps version, model and folder', async ($, on) => {
  await start($, on, 'space')
  const ui = await $.ui.mount(WELCOME)
  expect(await ui.find({ type: 'Text', text: /9\.9\.9.*Gargantua/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Opus · Max/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /~\/x/ })).toBeDefined()
  await ui.unmount()
})

test('stars are drawn behind the chat', async ($, on) => {
  await start($, on, 'space')
  const ui = await $.ui.mount(UNDERLAY)
  expect(await ui.find({ key: 'sky' })).toBeDefined()
  await ui.unmount()
})

test('every row of the picture is as wide as it says', async () => {
  expect(ART).toHaveLength(7)
  for (const row of ART) expect(row.map(r => r.text).join('')).toHaveLength(WIDTH)
})

test('stars stay inside their area and drift slowly', async () => {
  for (let f = 0; f < 400; f++) {
    const now = stars(100, 20, f)
    expect(now.every(s => s.x >= 0 && s.x < 100 && s.y >= 0 && s.y < 20)).toBe(true)
  }
  const a = stars(100, 20, 1), b = stars(100, 20, 2)
  expect(a.filter((s, i) => s.x !== b[i]?.x).length < a.length / 2).toBe(true)
})

test('the ledge is the row above the upper rule of the input box', async () => {
  const rule = (y: number) => ({ x: 0, y, columns: 20, rows: 1, kind: 'conversation' })
  expect(ledgeOf([rule(9), rule(11)], 20, 14)).toBe(6)
  expect(ledgeOf([rule(11)], 20, 14)).toBe(0)
})
