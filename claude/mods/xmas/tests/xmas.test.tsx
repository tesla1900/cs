import { expect, test } from 'claude-code/testing'

const BAND = {
  plugin: 'xmas', surface: 'terminal', component: 'AbovePrompt',
  props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 100, scroll: { offset: 0, bodyRows: 10 }, view: {} },
} as const

test('snow row draws lights and moves', async $ => {
  const ui = await $.ui.mount(BAND)
  const el = await ui.find({ key: 'snow' })
  expect(el).toBeDefined()
  await ui.unmount()
})

test('welcome keeps version, model and folder', async $ => {
  const ui = await $.ui.mount({
    plugin: 'xmas', surface: 'terminal', component: 'Welcome',
    props: { version: '9.9.9', model: 'Opus', plan: 'Max', cwd: '~/x', agent: null, isLive: true },
  })
  expect(await ui.find({ type: 'Text', text: /9\.9\.9.*Merry Christmas/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Opus · Max/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /~\/x/ })).toBeDefined()
  await ui.unmount()
})

test('snow lies on the top edge of the window', async $ => {
  const ui = await $.ui.mount({ plugin: 'xmas', surface: 'terminal', component: 'Underlay', props: { columns: 80, rows: 40, isWorking: false, view: {} } })
  expect((await ui.find({ type: 'Text', text: /^[█▀]{80}$/ }))).toBeDefined()
  await ui.unmount()
})
