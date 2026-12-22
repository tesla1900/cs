import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Ledge } from '../types'
import { drift, mounds, ROWS, SNOW } from './drift'

const ledge = atom({ plugin: 'xmas', key: 'ledge' } as const, 0 as Ledge)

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

  // The probe takes no room and draws nothing; it reports where the input box's top edge is (see probe.tsx).
  on('ui.render', { component: 'BesidePrompt' }, ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.floatColumns < 10) return next(e)
    const { Box, Client } = $.ui.resolve(e)
    const width = Math.min(20, e.props.floatColumns)

    return (
      <Box width={0} height={1}>
        <Box position="absolute" right={0} bottom={0} width={width} height={20}>
          <Client key="probe" module="./probe.tsx" width={width} height={20} />
        </Box>
      </Box>
    )
  })

  on('ui.message', async ($, e, next) => {
    const at = (e.data as { ledge?: unknown } | null)?.ledge
    if (typeof at === 'number' && at !== (await read($, ledge))) await update($, ledge, () => at)
    return next(e)
  })

  // Snow lying on the window's top edge and on the input box. It shows only in blank cells, so text always
  // wins; the engine asks for it in the fullscreen layout alone, and not under reduced motion.
  on('ui.render', { component: 'Underlay' }, async ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.rows < 15) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const { columns, rows } = e.props
    const up = await read($, ledge)

    return (
      <Box width={columns} height={rows}>
        <Box position="absolute" top={0} left={0} flexDirection="column" height={ROWS}>
          {drift(columns).map(line => <Text color={SNOW} wrap="truncate-end">{line}</Text>)}
        </Box>
        {up > 0 && up < rows - ROWS && (
          <Box position="absolute" top={rows - up} left={0} height={1}>
            <Text color={SNOW} wrap="truncate-end">{mounds(columns)}</Text>
          </Box>
        )}
      </Box>
    )
  })
}
