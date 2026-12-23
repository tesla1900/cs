import type { Register, RenderSurface } from 'claude-code'

import { find, short } from './find'

const MAX_LINKS = 8

async function copy($: any, text: string, what: string, surface: RenderSurface) {
  const r = await $.ui.copy({ text, surface })
  $.ui.toast(r.isCopied ? `✓ copied ${what}` : `couldn't copy (${r.reason})`)
}

function size(code: string): string {
  const n = code.split('\n').length
  return n === 1 ? '1 line' : `${n} lines`
}

export const register: Register = on => {
  // Under each finished code block: the exact source, however the screen wrapped it.
  on('ui.render', { component: 'CodeBlock' }, async ($, e, next) => {
    const code = e.props.source.replace(/\n+$/, '')
    if (!e.props.isClosed || code.trim() === '') return next(e)
    const { Box, Button, Text } = $.ui.resolve(e)
    return (
      <Box flexDirection="column">
        {await next(e)}
        <Button key="copy-code" plain onPress={p => copy($, code, size(code), p.surface)}>
          <Text color="success">⧉ copy</Text>
        </Button>
      </Box>
    )
  })

  // Under a reply: its links (full URL), and code blocks inside lists or quotes, which CodeBlock isn't asked for.
  on('ui.render', { component: 'AssistantMessage', surface: 'terminal' }, async ($, e, next) => {
    const { links, nested } = find(e.props.text)
    if (links.length === 0 && nested.length === 0) return next(e)
    const { Box, Button, Text } = $.ui.resolve(e)
    return (
      <Box flexDirection="column">
        {await next(e)}
        <Box flexDirection="column" paddingLeft={2}>
          {nested.map((code, i) => (
            <Button key={`code-${i}`} plain onPress={p => copy($, code, size(code), p.surface)}>
              <Text color="success">⧉ copy</Text> <Text dimColor>{short(code.trim().split('\n')[0]!, 50)}</Text>
            </Button>
          ))}
          {links.slice(0, MAX_LINKS).map((url, i) => (
            <Button key={`link-${i}`} plain onPress={p => copy($, url, 'link', p.surface)}>
              <Text color="success">⧉ copy link</Text> <Text dimColor>{short(url.replace(/^https?:\/\//, ''), 50)}</Text>
            </Button>
          ))}
          {links.length > 1 && (
            <Button key="all-links" plain onPress={p => copy($, links.join('\n'), `${links.length} links`, p.surface)}>
              <Text color="success">⧉ copy all {links.length} links</Text>
            </Button>
          )}
        </Box>
      </Box>
    )
  })
}
