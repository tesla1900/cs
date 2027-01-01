// The welcome picture: the cat in its space suit looking at the black hole. Generated from cs's own scene
// (lib/cs/space.py), one letter a pixel, two pixels to a cell.
const PALETTE: Record<string, string> = {
  A: '#201008',
  B: '#f0f0f8',
  C: '#803010',
  D: '#c86820',
  E: '#ffa0b0',
  F: '#f0a848',
  G: '#ffd8a0',
  H: '#fff0d8',
  I: '#000000',
  J: '#e89848',
  K: '#b86028',
  L: '#ffe8c0',
  M: '#182040',
  N: '#688098',
  O: '#ff9050',
  P: '#a0b0c8',
  Z: '#10131c',
}
const PIXELS = [
  '                          A               ',
  '    B     B            ACDDDCA            ',
  '   BEB   BEB          CDFGGFFDC           ',
  '   BBBBBBBBB         CFGHHIGGFDC          ',
  '   BJJKJKJJB        CFGHIIIIIGFDA         ',
  '   BJZJJJZJBACCDFFFFFGHIIIIIIIFDC         ',
  '   BJJLELJJB ACDFGHHHGHIIIIIIIFFC         ',
  '   BBMLLLMBB    ADFGHHCIIIIIIIIFFDCAA     ',
  'JJ  BBBBBBB         ADHFFGGGDAFCFFDDCCAA  ',
  '  BNBBBOBBBN         CHIII ACCFCCCCCCCAA  ',
  '   BBBBBBBBB         ADHIIIIIGCA          ',
  '     PB BP            ADHGIGGDA           ',
  '     OO OO             ACDDDCA            ',
  '                                          ',
]
export const WIDTH = 42

export type Run = { text: string; color?: string; backgroundColor?: string }

// Half blocks, neighbours of one look joined into one run.
export const ART: Run[][] = PIXELS.flatMap((top, y) => {
  if (y % 2 === 1) return []
  const row: Run[] = []
  for (let x = 0; x < WIDTH; x++) {
    const up = PALETTE[top[x] ?? ' ']
    const low = PALETTE[PIXELS[y + 1]?.[x] ?? ' ']
    const cell: Run =
      up === undefined ? (low === undefined ? { text: ' ' } : { text: '▄', color: low }) : { text: '▀', color: up, backgroundColor: low }
    const last = row[row.length - 1]
    if (last && last.text[0] === cell.text && last.color === cell.color && last.backgroundColor === cell.backgroundColor) last.text += cell.text
    else row.push(cell)
  }
  return [row]
})
