// What can be copied out of a reply's markdown, besides its top-level code blocks (those get their own button).

const FENCE = /^([ \t>]*(?:(?:[-*+]|\d+[.)])[ \t]+)?)(`{3,}|~{3,})(.*)$/

export type Found = { links: string[]; nested: string[] }

// A bare URL runs to the next space; the sentence's own punctuation and an unopened bracket are not part of it.
function trimUrl(raw: string): string {
  let url = raw
  for (;;) {
    const last = url[url.length - 1] ?? ''
    const isStray =
      '.,;:!?\'"*_~'.includes(last) ||
      (last === ')' && url.split(')').length > url.split('(').length) ||
      (last === ']' && url.split(']').length > url.split('[').length)
    if (!isStray) return url
    url = url.slice(0, -1)
  }
}

export function linksIn(prose: string): string[] {
  const urls: string[] = []
  // [text](url "title") first, whole, so its brackets never leak into the URL
  const rest = prose.replace(/\]\(<?(https?:\/\/(?:[^\s()<>]|\([^\s()<>]*\))+)>?(?:\s+"[^"]*")?\)/g, (_, url) => {
    urls.push(url)
    return '] '
  })
  for (const m of rest.matchAll(/https?:\/\/[^\s<>`|]+/g)) urls.push(trimUrl(m[0]))
  return [...new Set(urls)].filter(u => /^https?:\/\/[^/]/.test(u))
}

export function find(text: string): Found {
  const prose: string[] = []
  const nested: string[] = []
  let open: { mark: string; indent: string; body: string[] } | null = null
  for (const line of text.split('\n')) {
    if (open === null) {
      const m = FENCE.exec(line)
      if (m && !(m[2]![0] === '`' && m[3]!.includes('`'))) open = { mark: m[2]!, indent: m[1]!, body: [] }
      else prose.push(line)
      continue
    }
    const bare = line.replace(/^[ \t>]*/, '').trimEnd()
    if (bare.length >= open.mark.length && bare === open.mark[0]!.repeat(bare.length)) {
      // no indent, list mark or quote = a top-level block, which CodeBlock draws
      if (open.indent !== '' && open.body.length > 0) nested.push(open.body.join('\n'))
      open = null
      continue
    }
    // take off as much as the fence itself was pushed in by its list or quote
    let i = 0
    while (i < open.indent.length && (line[i] === ' ' || line[i] === '\t' || (line[i] === '>' && open.indent[i] === '>'))) i++
    open.body.push(line.slice(i))
  }
  return { links: linksIn(prose.join('\n')), nested }
}

export function short(s: string, max: number): string {
  if (s.length <= max) return s
  const tail = Math.floor((max - 1) / 3)
  return s.slice(0, max - 1 - tail) + '…' + s.slice(s.length - tail)
}
