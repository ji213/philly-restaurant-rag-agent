// Small text helpers shared by the sidebar, the composer and the cards

export const MAX_MESSAGE_LENGTH = 500 // matches ChatRequest.message max_length on the backend

// Cut text to at most `max` characters at a word boundary, marking the cut with an ellipsis
export function truncateAtWord(text: string, max: number): string {
  if (text.length <= max) return text
  const cut = text.slice(0, max)
  const lastSpace = cut.lastIndexOf(' ')
  const base = lastSpace > max / 2 ? cut.slice(0, lastSpace) : cut
  return base.replace(/[\s,;:.-]+$/, '') + '…'
}

// The sidebar's placeholder title until the AI title arrives (and the fallback if it never does)
export function trimTitle(message: string, max = 40): string {
  const oneLine = message.replace(/\s+/g, ' ').trim()
  if (!oneLine) return 'New chat'
  const capitalized = oneLine.charAt(0).toUpperCase() + oneLine.slice(1)
  return truncateAtWord(capitalized, max)
}
