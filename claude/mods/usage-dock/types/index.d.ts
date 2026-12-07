export type Meter = { label: string; percent: number; resetsAt?: number }
export type Usage = { meters: Meter[]; usd?: number }
/** First request of a prompt: hit %, ms since the previous request (undefined = session's first), tokens written */
export type LastHit = { pct: number; gapMs?: number; written: number }
export type CacheStats = {
  read: number
  written: number
  fresh: number
  lastEndAt: number
  last: LastHit | null
  history: number[]
}

declare module 'claude-code' {
  interface PluginState {
    'usage-dock': { usage: Usage | null; now: number; cache: CacheStats }
  }
}
