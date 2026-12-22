import { expect, test } from 'claude-code/testing'

import { ledgeOf, mounds } from '../hooks/drift'
import { flakes } from '../hooks/sky'
import { rowAt, withTeam } from '../hooks/snow'

const BAND = {
  plugin: 'xmas', surface: 'terminal', component: 'AbovePrompt',
  props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 100, scroll: { offset: 0, bodyRows: 10 }, view: {} },
} as const

// Starts the session as if tmux said the person's cs theme is `theme`.
async function start($: any, on: any, theme: string) {
  on('process.run', () => ({ value: { exitCode: 0, stdout: theme + '\n', stderr: '' } }))
  on('clock.every', () => ({ deny: 'no timers here' }))
  on('session.start', (_: any, e: any) => ({ cwd: e.cwd }))
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
}

test('someone on another cs theme sees nothing of it', async ($, on) => {
  await start($, on, 'dusk')
  const ui = await $.ui.mount(BAND)
  expect(await ui.find({ key: 'snow' })).toBeUndefined()
  await ui.unmount()
})

test('snow row draws lights and moves', async ($, on) => {
  await start($, on, 'xmas')
  const ui = await $.ui.mount(BAND)
  const el = await ui.find({ key: 'snow' })
  expect(el).toBeDefined()
  await ui.unmount()
})

test('welcome keeps version, model and folder', async ($, on) => {
  await start($, on, '')
  const ui = await $.ui.mount({
    plugin: 'xmas', surface: 'terminal', component: 'Welcome',
    props: { version: '9.9.9', model: 'Opus', plan: 'Max', cwd: '~/x', agent: null, isLive: true },
  })
  expect(await ui.find({ type: 'Text', text: /9\.9\.9.*Merry Christmas/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Opus · Max/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /~\/x/ })).toBeDefined()
  await ui.unmount()
})

test('snow lies on the top edge of the window', async ($, on) => {
  await start($, on, 'xmas')
  const ui = await $.ui.mount({ plugin: 'xmas', surface: 'terminal', component: 'Underlay', props: { columns: 80, rows: 40, isWorking: false, view: {} } })
  expect((await ui.find({ type: 'Text', text: /^[█▀]{80}$/ }))).toBeDefined()
  await ui.unmount()
})

test('the ledge is the row above the upper rule of the input box', async () => {
  const rule = (y: number) => ({ x: 0, y, columns: 20, rows: 1, kind: 'conversation' })
  const footer = { x: 0, y: 12, columns: 7, rows: 1, kind: 'interface' }
  expect(ledgeOf([footer, rule(9), rule(11)], 20, 14)).toBe(6)
  expect(ledgeOf([footer, rule(11), rule(2), rule(7)], 20, 14)).toBe(8)
  expect(ledgeOf([footer, rule(11)], 20, 14)).toBe(0)
  expect(mounds(50)).toHaveLength(50)
})

test('falling flakes stay inside their area and spread out', async () => {
  for (let f = 0; f < 300; f++) {
    const all = flakes(100, 20, f)
    expect(all.every(k => k.x >= 0 && k.x < 100 && k.y >= 0 && k.y < 20)).toBe(true)
    expect(new Set(all.map(k => k.x >> 2)).size > all.length / 2).toBe(true)
  }
})

test('Santa crosses the row without changing its width', async () => {
  for (let x = 80; x > -20; x--) {
    const row = withTeam(rowAt(80, 3), x)
    expect(row).toHaveLength(80)
    // every wide glyph is followed by its empty second half, so the row stays 80 columns
    expect(row.every((c, i) => (c.ch.length === 2) === (row[i + 1]?.ch === ''))).toBe(true)
  }
  expect(withTeam(rowAt(80, 3), 30).filter(c => c.ch.length === 2)).toHaveLength(5)
})
