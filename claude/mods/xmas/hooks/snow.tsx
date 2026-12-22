import type { ClientSurface } from 'claude-code'

// One row of slow snow with a few coloured bulbs in it. A frame a second and a half apart, one cell of
// movement each: a handful of bytes per frame over ssh. Holds still under reduced motion or out of focus.
const FLAKES = ['❅', '·', '❆', '*', '·']
const BULBS = ['red', 'yellow', 'green', 'cyan']
const TICK_MS = 150
const TICKS_PER_FRAME = 10

// Now and then Santa's team crosses the row, right to left (the way the glyphs face), one cell a tick. This row
// belongs to the mod, so unlike anything drawn behind the chat he is never cut up by text.
const TEAM = ['🦌', '🦌', '🦌', '🛷', '🎅']
const TRAIL = 6
const FIRST = 60 // ticks before the first flight (~9 s)
const EVERY = 1000 // ticks between two take-offs (~2.5 min)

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

// The row with the team's front at column `x`; a glyph is two cells wide and shows only when all of it fits.
export function withTeam(row: Cell[], x: number): Cell[] {
  const out = [...row]
  const put = (at: number, cell: Cell) => {
    if (at >= 0 && at < out.length) out[at] = cell
  }
  const end = x + TEAM.length * 2
  for (let i = x - 1; i <= end + TRAIL; i++) put(i, { ch: ' ' }) // clear sky around them
  TEAM.forEach((ch, i) => {
    const at = x + i * 2
    if (at < 0 || at + 1 >= out.length) return
    put(at, { ch })
    put(at + 1, { ch: '' })
  })
  for (let i = 1; i <= TRAIL; i += 2) put(end + i, { ch: i < 4 ? '*' : '·', color: 'yellow', dim: i > 2 })
  return out
}

type State = { frame: number; x: number | null }

export default function Snow(props: { columns: number }, surface: ClientSurface<State>) {
  const { Box, Text } = surface.elements
  if (surface.state === undefined) {
    let ticks = 0
    let wasFlying = false
    surface.setState({ frame: 0, x: null })
    surface.every(TICK_MS, () => {
      if (!surface.isWindowFocused || surface.isMotionReduced) return
      ticks++
      const flown = (ticks - FIRST) % EVERY
      const x = surface.columns - flown
      const isFlying = ticks >= FIRST && x > -(TEAM.length * 2 + TRAIL)
      if (isFlying || wasFlying || ticks % TICKS_PER_FRAME === 0) {
        surface.setState({ frame: Math.floor(ticks / TICKS_PER_FRAME), x: isFlying ? x : null })
      }
      wasFlying = isFlying
    })
  }
  const { frame, x } = surface.state ?? { frame: 0, x: null }
  const snow = rowAt(props.columns, frame)
  const cells = x === null ? snow : withTeam(snow, x)
  // runs of blanks are one string, so the tree stays small
  const parts: any[] = []
  let blanks = ''
  for (const c of cells) {
    if (c.ch === '') continue // the second half of a wide glyph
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
