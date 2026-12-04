export type Meter = { label: string; percent: number; resetsAt?: number }
export type Usage = { meters: Meter[]; usd?: number }

declare module 'claude-code' {
  interface PluginState {
    'usage-dock': { usage: Usage | null; now: number }
  }
}
