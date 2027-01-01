import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Ledge } from '../types'
import { ART, WIDTH } from './art'

const ledge = atom({ plugin: 'space', key: 'ledge' } as const, 0 as Ledge)
const isOn = atom({ plugin: 'space', key: 'isOn' } as const, false)

// Shows only for someone whose cs theme is Gargantua ("space"); outside cs it stays off. A background session has
// no TMUX_PANE of its own, so look for it in the processes that started it (Linux only).
const THEME = [
  'pane=$TMUX_PANE; p=$$',
  'while [ -z "$pane" ] && [ "${p:-0}" -gt 1 ] && [ -r "/proc/$p/status" ]; do',
  '  pane=$(tr "\\0" "\\n" < "/proc/$p/environ" 2>/dev/null | sed -n "s/^TMUX_PANE=//p")',
  '  p=$(sed -n "s/^PPid:[^0-9]*//p" "/proc/$p/status")',
  'done',
  'if [ -n "$pane" ]; then tmux display-message -p -t "$pane" "#{@t_name}"; fi',
].join('\n')

const WORDS = [
  'Orbiting Gargantua', 'Bending spacetime', 'Chasing the black hole', 'Crossing the event horizon', 'Docking',
  'Dodging asteroids', 'Plotting a slingshot', 'Counting stars', 'Herding space cats', 'Warming up the thrusters',
  'Listening for gravity waves', 'Losing seven years an hour', 'Polishing the helmet', 'Decoding the bookshelf',
]

// Same words in, same space word out: the line keeps one phrase for the whole turn.
function cosmic(word: string): string {
  let n = 0
  for (const ch of word) n = (n * 31 + ch.charCodeAt(0)) >>> 0
  return WORDS[n % WORDS.length] ?? word
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const check = async () => {
      const r = await $.process.run(['sh', '-c', THEME], { timeoutMs: 5000 }).catch(() => null)
      if (r === null) return // tmux was busy: keep what we have
      const want = r.stdout.trim() === 'space'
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
      <Box flexDirection="row" flexWrap="wrap" columnGap={2}>
        <Box flexDirection="column" width={WIDTH} flexShrink={0}>
          {ART.map(row => (
            <Text wrap="truncate-end">
              {row.map(run => <Text color={run.color} backgroundColor={run.backgroundColor}>{run.text}</Text>)}
            </Text>
          ))}
        </Box>
        <Box flexDirection="column" justifyContent="center">
          <Text>
            <Text bold>Claude Code</Text>
            <Text dimColor> v{p.version}</Text>
            <Text color="#3fdcff">  ✦ Gargantua</Text>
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
    return next({ ...e, props: { ...e.props, word: `✦ ${cosmic(e.props.word)}` } })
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

  // Stars behind the chat. They show only in blank cells, so text always wins, and never in the input box; the
  // engine asks for this in the fullscreen layout alone, and not under reduced motion.
  on('ui.render', { component: 'Underlay' }, async ($, e, next) => {
    if (!(await read($, isOn))) return next(e)
    if (e.surface !== 'terminal' || e.props.rows < 15) return next(e)
    const { Box, Client } = $.ui.resolve(e)
    const { columns, rows } = e.props
    const up = await read($, ledge)
    const sky = rows - (up > 0 ? up + 1 : 10)
    if (sky < 2) return next(e)

    return (
      <Box width={columns} height={rows}>
        <Box position="absolute" top={0} left={0} width={columns} height={sky}>
          <Client key="sky" module="./sky.tsx" width={columns} height={sky} props={{ columns, rows: sky }} />
        </Box>
      </Box>
    )
  })
}
