import { atom, read, update } from 'claude-code'
import type { Register, SessionUsage, SessionMeasureInput } from 'claude-code'

import type { CacheStats, Meter, Usage } from '../types'

const usage = atom({ plugin: 'usage-dock', key: 'usage' } as const, null)
const now = atom({ plugin: 'usage-dock', key: 'now' } as const, 0)
const EMPTY_CACHE: CacheStats = { read: 0, written: 0, fresh: 0, lastEndAt: 0, last: null, history: [] }
const cache = atom({ plugin: 'usage-dock', key: 'cache' } as const, EMPTY_CACHE)
const HISTORY = 8

// First request of a prompt: hit = share of its input the prompt cache served
function hitPct(read: number, written: number, fresh: number): number {
  const total = read + written + fresh
  return total > 0 ? (read / total) * 100 : 0
}

function hitColor(p: number) {
  return p >= 80 ? 'success' : p >= 20 ? 'warning' : 'error'
}

function hitMark(p: number): string {
  return p >= 80 ? '●' : p >= 20 ? '◐' : '✗'
}

function ago(ms: number): string {
  const mins = Math.round(ms / 60000)
  if (mins < 1) return 'just now'
  if (mins >= 60) return `${Math.floor(mins / 60)}h${mins % 60}m gap`
  return `${mins}m gap`
}

function kTokens(n: number): string {
  return n >= 1000 ? `${Math.round(n / 1000)}k` : `${n}`
}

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

  // Every main-loop model request: add its cache figures; the first of each
  // prompt (index 0) also records the gap since the previous request.
  on('turn.step', async function* ($, e, next) {
    const startedAt = Date.now()
    const r = yield* next(e)
    if (e.agentId === undefined && r.usage) {
      const u = r.usage
      await update($, cache, c => {
        const out: CacheStats = {
          ...c,
          read: c.read + u.cache_read_input_tokens,
          written: c.written + u.cache_creation_input_tokens,
          fresh: c.fresh + u.input_tokens,
          lastEndAt: Date.now(),
        }
        if (e.index === 0) {
          const pct = hitPct(u.cache_read_input_tokens, u.cache_creation_input_tokens, u.input_tokens)
          const gapMs = c.lastEndAt > 0 ? startedAt - c.lastEndAt : undefined
          out.last = { pct, gapMs, written: u.cache_creation_input_tokens }
          // the session's very first request can't hit: keep it out of the dots
          if (gapMs !== undefined) out.history = [...c.history, pct].slice(-HISTORY)
        }
        return out
      })
    }
    return r
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)

    const u = await read($, usage)
    const nowMs = await read($, now)
    const c = await read($, cache)
    if (u === null || u.meters.length === 0) return next(e)
    const total = c.read + c.written + c.fresh
    const last = c.last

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
        {total > 0 && (
          <Text>
            <Text dimColor>cache </Text>
            <Text color={hitColor(hitPct(c.read, c.written, c.fresh))}>
              {Math.round(hitPct(c.read, c.written, c.fresh))}%
            </Text>
          </Text>
        )}
        {last !== null && (
          <Text>
            <Text dimColor>last </Text>
            {last.gapMs === undefined ? (
              <Text dimColor>new session</Text>
            ) : (
              <Text>
                <Text color={hitColor(last.pct)}>
                  {last.pct >= 80 ? '✓' : hitMark(last.pct)}
                  {Math.round(last.pct)}%
                </Text>
                <Text dimColor> · {ago(last.gapMs)}</Text>
                {last.pct < 20 && <Text color="error"> · {kTokens(last.written)} rewritten</Text>}
              </Text>
            )}
          </Text>
        )}
        {c.history.length > 1 && (
          <Text>
            {c.history.map(p => (
              <Text color={hitColor(p)}>{hitMark(p)}</Text>
            ))}
          </Text>
        )}
        {u.usd !== undefined && <Text dimColor>${u.usd.toFixed(2)}</Text>}
      </Box>
    )
  })
}
