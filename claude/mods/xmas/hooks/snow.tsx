import type { ClientSurface } from 'claude-code'

// One row of slow snow with a few coloured bulbs in it. A frame a second and a half apart, one cell of
// movement each: a handful of bytes per frame over ssh. Holds still under reduced motion or out of focus.
const FLAKES = ['❅', '·', '❆', '*', '·']
const BULBS = ['red', 'yellow', 'green', 'cyan']
const FRAME_MS = 1500

type Cell = { ch: string; color?: string; dim?: boolean }

export function rowAt(columns: number, frame: number): Cell[] {
  const row: Cell[] = Array.from({ length: columns }, () => ({ ch: ' ' }))
  for (let i = 0, x = 3; x < columns; i++, x += 7 + ((i * 5) % 4)) {
    if (i % 2 === 1) {
      // a bulb: stays put and blinks, never two neighbours at once
      row[x] = { ch: '●', color: BULBS[(i >> 1) % BULBS.length], dim: (frame + (i >> 1)) % 3 === 0 }
    } else {
      // a flake: sways a cell to each side of its place
      const sway = [0, 1, 0, -1][(frame + i) % 4] ?? 0
      const at = Math.min(columns - 1, Math.max(0, x + sway))
      row[at] = { ch: FLAKES[(i >> 1) % FLAKES.length] ?? '·', dim: i % 4 === 0 }
    }
  }
  return row
}

export default function Snow(props: { columns: number }, surface: ClientSurface<number>) {
  const { Box, Text } = surface.elements
  if (surface.state === undefined) {
    let frame = 0
    surface.setState(0)
    surface.every(FRAME_MS, () => {
      if (surface.isWindowFocused && !surface.isMotionReduced) surface.setState(++frame)
    })
  }
  const cells = rowAt(props.columns, surface.state ?? 0)
  // runs of blanks are one string, so the tree stays small
  const parts: any[] = []
  let blanks = ''
  for (const c of cells) {
    if (c.ch === ' ') {
      blanks += ' '
      continue
    }
    parts.push(blanks, <Text color={c.color} dimColor={c.dim}>{c.ch}</Text>)
    blanks = ''
  }
  return (
    <Box height={1}>
      <Text wrap="truncate-end">{parts}</Text>
    </Box>
  )
}
