import type { ClientSurface } from 'claude-code'

import { ledgeOf } from './drift'

// Draws nothing: floats at the foot of the window only to learn where the input box's top edge is.
export default function Probe(_: unknown, surface: ClientSurface) {
  const { Box, Text } = surface.elements
  if (surface.rows > 0) surface.post({ ledge: ledgeOf(surface.beneath, surface.columns, surface.rows) })
  return <Box><Text> </Text></Box>
}
