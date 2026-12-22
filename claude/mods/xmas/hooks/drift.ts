// Settled snow along the top edge of the window: an uneven lower edge and a few icicles.
export const ROWS = 2
export const SNOW = '#dcebf7'

export function drift(columns: number): string[] {
  const at = (x: number) => Math.sin(x * 0.21) + Math.sin(x * 0.083 + 2) + Math.sin(x * 0.57 + 1) * 0.5
  const row = (fn: (x: number) => string) => Array.from({ length: columns }, (_, x) => fn(x)).join('')
  return [
    row(x => (at(x) > 0.1 ? '█' : '▀')),
    row(x => (at(x) > 1.2 ? '▀' : at(x) > 0.1 && x % 7 === 0 ? '╵' : ' ')),
  ]
}

// Snow lying on the input box's top edge: one row of low mounds, never quite bare.
export function mounds(columns: number): string {
  const at = (x: number) => Math.sin(x * 0.17 + 1) + Math.sin(x * 0.071) + Math.sin(x * 0.43) * 0.4
  return Array.from({ length: columns }, (_, x) => '▂▂▃▃▄▅'[Math.max(0, Math.min(5, Math.floor((at(x) + 1.6) * 1.5)))]).join('')
}

type Shape = { x: number; y: number; columns: number; rows: number; kind: string }

// The input box's two rules are the lowest two full-width one-row shapes under the probe. Answers how many
// rows up from the foot the row above the upper rule is, or 0 when both rules aren't in reach.
export function ledgeOf(shapes: readonly Shape[], columns: number, rows: number): number {
  const rules = shapes
    .filter(s => s.kind === 'conversation' && s.rows === 1 && s.x <= 0 && s.columns >= columns)
    .map(s => s.y)
    .sort((a, b) => b - a)
  const upper = rules[1]
  return columns < 1 || upper === undefined ? 0 : rows - upper + 1
}
