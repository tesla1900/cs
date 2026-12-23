import { expect, test } from 'claude-code/testing'

import { find } from '../hooks/find'

test('links: markdown, bare, punctuation, brackets, duplicates', () => {
  const t = 'See [doc](https://a.io/x_(y)?q=1&b=2) and https://b.io/long/path. (https://c.io/z) **https://d.io** https://b.io/long/path'
  expect(find(t).links).toEqual(['https://a.io/x_(y)?q=1&b=2', 'https://b.io/long/path', 'https://c.io/z', 'https://d.io'])
})

test('links inside code blocks are left to the block; nested blocks lose their indent', () => {
  const t = '```sh\ncurl https://in.code\n```\n1. run:\n   ```sh\n   a\n     b\n   ```\n'
  const f = find(t)
  expect(f.links).toEqual([])
  expect(f.nested).toEqual(['a\n  b'])
})

test('pressing copy puts the whole source on the clipboard', async ($, on) => {
  const copied: string[] = []
  on('ui.copy', (_: any, e: any) => { copied.push(e.text); return { value: { isCopied: true } } })
  on('ui.toast', () => ({ value: undefined }))
  on('ui.render', ($: any, e: any) => { const { Text } = $.ui.resolve(e); return <Text>engine</Text> })
  const ui = await $.ui.mount({ plugin: 'copy-buttons', surface: 'terminal', component: 'CodeBlock', props: { language: 'sh', source: 'one\ntwo\n', isClosed: true } } as any)
  await ui.press({ key: 'copy-code' })
  expect(copied).toEqual(['one\ntwo'])
  await ui.unmount()
})
