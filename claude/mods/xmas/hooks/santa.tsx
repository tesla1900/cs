import type { ClientSurface } from 'claude-code'

// Santa's sleigh and two reindeer crossing the chat, two pixels to a cell (▀ ▄). Same art as cs's own scene.
const FRAME_MS = 150
const FIRST = 60 // frames before the first flight (~9 s)
const EVERY = 1000 // frames between two take-offs (~2.5 min)
const SLEIGH = [
  '....W..........', '....RRR........', '.....RRRR......', '.SS..WWWWW.....', 'SSSS.FFKF......', 'SSSSSWWWWW.....',
  'SSSSRRWWRRRRK..', 'HHSSRRRRRR...HH', 'HHHHHHHHHHHHHH.', '.HHHHHHHHHHHH..', '..Y...Y...Y...Y', 'YYYYYYYYYYYYYY.',
]
const DEER = ['......A.A..', '.....AAAA..', '.......DDD.', '......DDKDN', '.....DDD.L.', 'LDDDDDDD...', '.DDDDDDD...', '.DLLLLD....']
const LEGS = [
  ['DD.....DD..', 'D.......DD.'], ['.DD...DD...', '..D...D....'], ['..DD.DD....', '...D.D.....'], ['.DD...DD...', '.D.....D...'],
]
const COLORS: Record<string, string> = {
  R: '#ff4545', W: '#f4f9ff', F: '#f0c09a', K: '#241a18', S: '#8a6240', H: '#a3282f', Y: '#f6cd68', D: '#9a6b45', L: '#cfa57c', A: '#d8c19a', N: '#ff4545',
}
export const WIDTH = 41
export const ROWS = 7

export type Run = { text: string; fg?: string; bg?: string }

// One picture of the team, as rows of same-coloured runs.
export function team(frame: number): Run[][] {
  const px: (string | undefined)[][] = Array.from({ length: ROWS * 2 }, () => Array<string | undefined>(WIDTH).fill(undefined))
  const stamp = (rows: string[], x: number, y: number) =>
    rows.forEach((row, j) => [...row].forEach((ch, i) => {
      const line = px[y + j]
      if (ch !== '.' && line && x + i < WIDTH) line[x + i] = ch === 'N' && x < 28 ? COLORS.K : COLORS[ch]
    }))
  const lift = (d: number) => (Math.sin(frame * 0.2 - d * 0.8) > 0 ? 1 : 0)
  const rein = px[6 + lift(2)]
  if (rein) for (let x = 12; x < 31; x++) rein[x] = COLORS.Y
  for (const d of [0, 1]) stamp([...DEER, ...(LEGS[(frame + d) % 4] ?? [])], 17 + 12 * d, lift(1 - d))
  stamp(SLEIGH, 0, lift(2))
  return Array.from({ length: ROWS }, (_, r) => {
    const runs: Run[] = []
    for (let x = 0; x < WIDTH; x++) {
      const top = px[r * 2]?.[x]
      const low = px[r * 2 + 1]?.[x]
      const cell: Run = top ? { text: '▀', fg: top, bg: low } : low ? { text: '▄', fg: low } : { text: ' ' }
      const last = runs[runs.length - 1]
      if (last && last.fg === cell.fg && last.bg === cell.bg && last.text[0] === cell.text) last.text += cell.text
      else runs.push(cell)
    }
    return runs
  })
}

// Cuts a row to the columns from `from` up to `to` of the picture.
export function clip(runs: Run[], from: number, to: number): Run[] {
  let x = 0
  return runs.flatMap(r => {
    const start = Math.max(0, from - x)
    const end = Math.min(r.text.length, to - x)
    x += r.text.length
    return end > start ? [{ ...r, text: r.text.slice(start, end) }] : []
  })
}

export default function Santa(props: { columns: number }, surface: ClientSurface<number>) {
  const { Box, Text } = surface.elements
  const { columns } = props
  if (surface.state === undefined) {
    let tick = -FIRST
    surface.setState(-1)
    surface.every(FRAME_MS, () => {
      if (!surface.isWindowFocused || surface.isMotionReduced) return
      tick = tick + 1 >= EVERY ? 0 : tick + 1
      const flight = surface.columns + WIDTH
      if (tick >= 0 && tick <= flight) surface.setState(tick < flight ? tick : -1) // still between two flights
    })
  }
  const at = surface.state ?? -1
  if (at < 0) return <Box><Text> </Text></Box>
  const x = at - WIDTH + 1
  const rows = team(at).map(r => clip(r, Math.max(0, -x), Math.min(WIDTH, columns - x)))
  return (
    <Box flexDirection="column" marginLeft={Math.max(0, x)}>
      {rows.map(r => <Text wrap="truncate-end">{r.map(c => <Text color={c.fg} backgroundColor={c.bg}>{c.text}</Text>)}</Text>)}
    </Box>
  )
}
