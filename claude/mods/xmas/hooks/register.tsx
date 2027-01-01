import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Ledge } from '../types'
import { drift, mounds, ROWS, SNOW } from './drift'

const ledge = atom({ plugin: 'xmas', key: 'ledge' } as const, 0 as Ledge)
const isOn = atom({ plugin: 'xmas', key: 'isOn' } as const, false)

// Inside a cs tmux session the look follows that person's cs theme; anywhere else it is simply on.
// A background session has no TMUX_PANE of its own, so look for it in the processes that started it (Linux only).
const THEME = [
  'pane=$TMUX_PANE; p=$$',
  'while [ -z "$pane" ] && [ "${p:-0}" -gt 1 ] && [ -r "/proc/$p/status" ]; do',
  '  pane=$(tr "\\0" "\\n" < "/proc/$p/environ" 2>/dev/null | sed -n "s/^TMUX_PANE=//p")',
  '  p=$(sed -n "s/^PPid:[^0-9]*//p" "/proc/$p/status")',
  'done',
  'if [ -n "$pane" ]; then tmux display-message -p -t "$pane" "#{@t_name}"; fi',
].join('\n')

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
  on('session.start', async ($, e, next) => {
    const check = async () => {
      const r = await $.process.run(['sh', '-c', THEME], { timeoutMs: 5000 }).catch(() => null)
      const theme = r?.stdout.trim() ?? ''
      const want = theme === '' || theme === 'xmas'
      if (want !== (await read($, isOn))) await update($, isOn, () => want)
    }
    await check()
    $.clock.every(30000, () => void check())
    return next(e)
  })

  on('ui.render', { component: 'Welcome' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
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
  on('ui.render', { component: 'Spinner' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
    if (e.surface !== 'terminal' || e.props.message !== null) return next(e)
    return next({ ...e, props: { ...e.props, word: `❅ ${festive(e.props.word)}` } })
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
    if (e.surface !== 'terminal' || e.props.hasSurvey || e.props.bodyColumns < 20) return next(e)
    const { Client } = $.ui.resolve(e)
    const columns = Math.min(e.props.bodyColumns, 400)

    return <Client key="snow" module="./snow.tsx" props={{ columns }} width={columns} height={1} />
  })

  // The probe takes no room and draws nothing; it reports where the input box's top edge is (see probe.tsx).
  on('ui.render', { component: 'BesidePrompt' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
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

  // Snow falling behind the chat, and lying on the window's top edge and the input box. It shows only in blank cells, so text always
  // wins; the engine asks for it in the fullscreen layout alone, and not under reduced motion.
  on('ui.render', { component: 'Underlay' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
    if (e.surface !== 'terminal' || e.props.rows < 15) return next(e)
    const { Box, Client, Text } = $.ui.resolve(e)
    const { columns, rows } = e.props
    const up = await read($, ledge)
    // flakes land above the bars and lights, never in the input box
    const sky = rows - ROWS - (up > 0 ? up + 2 : 10)

    return (
      <Box width={columns} height={rows}>
        <Box position="absolute" top={0} left={0} flexDirection="column" height={ROWS}>
          {drift(columns).map(line => <Text color={SNOW} wrap="truncate-end">{line}</Text>)}
        </Box>
        {sky > 1 && (
          <Box position="absolute" top={ROWS} left={0} width={columns} height={sky}>
            <Client key="sky" module="./sky.tsx" width={columns} height={sky} props={{ columns, rows: sky }} />
          </Box>
        )}
        {up > 0 && up < rows - ROWS && (
          <Box position="absolute" top={rows - up} left={0} height={1}>
            <Text color={SNOW} wrap="truncate-end">{mounds(columns)}</Text>
          </Box>
        )}
      </Box>
    )
  })
}
