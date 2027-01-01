/** Rows from the window's foot up to the row just above the input box; 0 while unknown. */
export type Ledge = number

declare module 'claude-code' {
  interface PluginState {
    space: { ledge: Ledge; isOn: boolean }
  }
}
