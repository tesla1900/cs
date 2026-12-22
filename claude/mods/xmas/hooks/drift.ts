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
