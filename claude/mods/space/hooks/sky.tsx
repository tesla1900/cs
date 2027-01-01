import type { ClientSurface } from 'claude-code'

// Stars drifting slowly behind the chat: the near ones faster than the far ones, a few of them twinkling, and a
// shooting star about once a minute. A handful of cells changes per frame, so it stays cheap over ssh.
const FRAME_MS = 600
const COMET_EVERY = 100 // frames, about a minute
const TAIL = ['✦', '─', '─', '╌', '·']

function hash(a: number, b: number): number {
  let n = Math.imul(a + 1, 374761393) ^ Math.imul(b + 1, 668265263)
  n = Math.imul(n ^ (n >>> 13), 1274126177)
  return (n ^ (n >>> 16)) >>> 0
}

export type Star = { x: number; y: number; ch: string; color: string }

export function stars(columns: number, rows: number, frame: number): Star[] {
  if (columns < 2 || rows < 2) return []
  const count = Math.min(56, Math.ceil((columns * rows) / 90))
  const all = Array.from({ length: count }, (_, i) => {
    const near = i % 5 === 0
    const gone = Math.floor(frame / (near ? 3 : 9 + (i % 4) * 3)) + (hash(i, 3) % columns)
    const y = hash(i, Math.floor(gone / columns)) % rows // a new row each time round
    const lit = (frame + i * 7) % 23 < 2
    const ch = near ? (lit ? '✦' : '⋆') : i % 3 === 0 ? '.' : '·'
    const color = near ? (i % 10 === 0 ? '#ffc457' : '#a3c8ff') : lit ? '#d8e5f6' : '#4a5f82'
    return { x: columns - 1 - (gone % columns), y, ch, color }
  })
  const flown = frame % COMET_EVERY
  if (frame >= COMET_EVERY && flown < 9) {
    const n = Math.floor(frame / COMET_EVERY)
    const x0 = (hash(n, 11) % Math.max(1, Math.floor(columns / 2))) + flown * 5
    const y = hash(n, 12) % Math.max(1, Math.floor(rows / 2))
    TAIL.forEach((ch, i) => {
      const x = x0 - i
      if (x >= 0 && x < columns) all.push({ x, y, ch, color: i === 0 ? '#ffffff' : i < 3 ? '#a3c8ff' : '#4a5f82' })
    })
  }
  return all
}

export default function Sky(props: { columns: number; rows: number }, surface: ClientSurface<number>) {
  const { Box, Text } = surface.elements
  if (surface.state === undefined) {
    let frame = 0
    surface.setState(0)
    surface.every(FRAME_MS, () => {
      if (surface.isWindowFocused && !surface.isMotionReduced) surface.setState(++frame)
    })
  }
  return (
    <Box width={props.columns} height={props.rows}>
      {stars(props.columns, props.rows, surface.state ?? 0).map(s => (
        <Box position="absolute" left={s.x} top={s.y}>
          <Text color={s.color}>{s.ch}</Text>
        </Box>
      ))}
    </Box>
  )
}
