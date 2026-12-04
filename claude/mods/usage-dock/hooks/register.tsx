import { atom, read, update } from 'claude-code'
import type { Register, SessionUsage, SessionMeasureInput } from 'claude-code'

import type { Meter, Usage } from '../types'

const usage = atom({ plugin: 'usage-dock', key: 'usage' } as const, null)
const now = atom({ plugin: 'usage-dock', key: 'now' } as const, 0)

const WINDOW_LABELS: Record<string, string> = { five_hour: '5h', seven_day: '7d', spend_limit: '$lim' }
const BAR_CELLS = 6

function toUsage(u: SessionUsage | SessionMeasureInput): Usage {
  const meters: Meter[] = []
  if (u.context.percent !== undefined) meters.push({ label: 'ctx', percent: u.context.percent })
  for (const w of u.rateLimits) {
    const at = w.resetsAt ? Date.parse(w.resetsAt) : NaN
    meters.push({
      label: WINDOW_LABELS[w.kind] ?? w.kind,
      percent: w.percentUsed,
      resetsAt: Number.isNaN(at) ? undefined : at,
    })
  }
  return { meters, usd: u.cost?.usd }
}

function bar(percent: number): string {
  const filled = Math.max(0, Math.min(BAR_CELLS, Math.round((percent / 100) * BAR_CELLS)))
  return '▰'.repeat(filled) + '▱'.repeat(BAR_CELLS - filled)
}

function color(percent: number) {
  return percent >= 90 ? 'error' : percent >= 70 ? 'warning' : 'success'
}

function timeLeft(at: number, nowMs: number): string {
  const mins = Math.max(0, Math.round((at - nowMs) / 60000))
  if (mins >= 1440) return `${Math.floor(mins / 1440)}d${Math.floor((mins % 1440) / 60)}h`
  if (mins >= 60) return `${Math.floor(mins / 60)}h${mins % 60}m`
  return `${mins}m`
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const first = await $.session.usage()
    await update($, usage, () => toUsage(first))
    await update($, now, () => Date.now())
    $.clock.every(60000, () => void update($, now, () => Date.now()))

    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    await update($, usage, () => toUsage(e))
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)

    const u = await read($, usage)
    const nowMs = await read($, now)
    if (u === null || u.meters.length === 0) return next(e)

    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box flexDirection="row" justifyContent="flex-end" columnGap={2} width={e.props.bodyColumns}>
        {u.meters.map(m => (
          <Text>
            <Text dimColor>{m.label} </Text>
            <Text color={color(m.percent)}>{bar(m.percent)}</Text>
            <Text> {Math.round(m.percent)}%</Text>
            {m.resetsAt !== undefined && <Text dimColor> {timeLeft(m.resetsAt, nowMs)}</Text>}
          </Text>
        ))}
        {u.usd !== undefined && <Text dimColor>${u.usd.toFixed(2)}</Text>}
      </Box>
    )
  })
}
