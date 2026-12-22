import type { ClientSurface } from 'claude-code'

// Snow falling behind the chat, from the window's top edge down to the band above the input box.
const FRAME_MS = 450
const GLYPHS = ['·', '❅', '·', '*', '❆', '·']

function hash(a: number, b: number): number {
  let n = Math.imul(a + 1, 374761393) ^ Math.imul(b + 1, 668265263)
  n = Math.imul(n ^ (n >>> 13), 1274126177)
  return (n ^ (n >>> 16)) >>> 0
}

export type Flake = { x: number; y: number; ch: string; near: boolean }

// Every flake has its own speed and sway, and a new column each time it starts again at the top.
export function flakes(columns: number, rows: number, frame: number): Flake[] {
  if (columns < 2 || rows < 2) return []
  const count = Math.min(48, Math.ceil((columns * rows) / 110))
  return Array.from({ length: count }, (_, i) => {
    const near = i % 3 === 0
    const fallen = Math.floor(frame / (near ? 1 : 2 + (i % 2))) + (hash(i, 7) % rows)
    const x = hash(i, Math.floor(fallen / rows)) % columns
    const sway = Math.round(Math.sin(fallen * 0.45 + i))
    return { x: Math.max(0, Math.min(columns - 1, x + sway)), y: fallen % rows, ch: GLYPHS[i % GLYPHS.length] ?? '·', near }
  })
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
      {flakes(props.columns, props.rows, surface.state ?? 0).map(f => (
        <Box position="absolute" left={f.x} top={f.y}>
          <Text color={f.near ? '#dcebf7' : '#8fa9bd'}>{f.ch}</Text>
        </Box>
      ))}
    </Box>
  )
}
