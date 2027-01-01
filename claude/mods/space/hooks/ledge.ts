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
