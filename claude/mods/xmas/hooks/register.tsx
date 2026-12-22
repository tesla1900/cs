import type { Register } from 'claude-code'

import { drift, ROWS, SNOW } from './drift'

const WORDS = [
  'Decking the halls', 'Wrapping presents', 'Checking the list twice', 'Baking gingerbread', 'Trimming the tree',
  'Building a snowman', 'Feeding the reindeer', 'Jingling bells', 'Stirring the cocoa', 'Shovelling snow',
  'Untangling the lights', 'Loading the sleigh',
]

// Same words in, same festive word out: the line keeps one phrase for the whole turn.
function festive(word: string): string {
  let n = 0
  for (const ch of word) n = (n * 31 + ch.charCodeAt(0)) >>> 0
  return WORDS[n % WORDS.length] ?? word
}

// Colour runs per row: [text, colour]
const TREE: [string, string][][] = [
  [['  ❅      ', 'white'], ['★', 'yellow'], ['     ❆  ', 'white']],
  [['      ', 'white'], ['  ▟', 'green'], ['●', 'red'], ['▙', 'green'], ['  ·   ', 'white']],
  [['   ·  ', 'white'], [' ▟█', 'green'], ['█', 'green'], ['●', 'yellow'], ['▙', 'green'], ['   ❅ ', 'white']],
  [[' ❆    ', 'white'], ['▟', 'green'], ['●', 'cyan'], ['██', 'green'], ['●', 'red'], ['█▙', 'green'], ['    ', 'white']],
  [['▁▁▁▁▁▁▁▁▁', 'white'], ['█', '#8a5a3c'], ['▁▁▁▁▁▁▁▁', 'white']],
]

export const register: Register = on => {
  on('ui.render', { component: 'Welcome' }, ($, e, next) => {
    if (e.surface !== 'terminal') return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const p = e.props

    return (
      <Box flexDirection="row" columnGap={2}>
        <Box flexDirection="column">
          {TREE.map(row => (
            <Text>{row.map(([text, color]) => <Text color={color}>{text}</Text>)}</Text>
          ))}
        </Box>
        <Box flexDirection="column">
          <Text> </Text>
          <Text>
            <Text bold>Claude Code</Text>
            <Text dimColor> v{p.version}</Text>
            <Text color="red">  Merry Christmas</Text>
          </Text>
          <Text dimColor>{[p.model, p.plan].filter(Boolean).join(' · ')}</Text>
          <Text dimColor>{[p.agent ? `@${p.agent}` : '', p.cwd].filter(Boolean).join(' · ')}</Text>
        </Box>
      </Box>
    )
  })

  // Only the playful word changes; a message (retrying, compacting, ...) stays as the engine wrote it.
  on('ui.render', { component: 'Spinner' }, ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.message !== null) return next(e)
    return next({ ...e, props: { ...e.props, word: `❅ ${festive(e.props.word)}` } })
  })

  on('ui.render', { component: 'AbovePrompt' }, ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.hasSurvey || e.props.bodyColumns < 20) return next(e)
    const { Client } = $.ui.resolve(e)
    const columns = Math.min(e.props.bodyColumns, 400)

    return <Client key="snow" module="./snow.tsx" props={{ columns }} width={columns} height={1} />
  })

  // Snow lying on the top edge of the window. It shows only in blank cells, so text always wins;
  // the engine asks for it in the fullscreen layout alone, and not under reduced motion.
  on('ui.render', { component: 'Underlay' }, ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.rows < 15) return next(e)
    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box flexDirection="column" height={ROWS}>
        {drift(e.props.columns).map(line => <Text color={SNOW} wrap="truncate-end">{line}</Text>)}
      </Box>
    )
  })
}
