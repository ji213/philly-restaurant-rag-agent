import type { RestaurantCard } from '../types'

// ---------- price ----------

// Yelp's price level arrives as a feature flag: PriceRange2_1 .. PriceRange2_4 -> "$" .. "$$$$"
export function priceLevel(features: string[]): string | null {
  for (const feature of features) {
    const match = /^PriceRange2_([1-4])$/.exec(feature)
    if (match) return '$'.repeat(Number(match[1]))
  }
  return null
}

// ---------- categories ----------

// Labels that apply to almost every result and say nothing useful on a card
const GENERIC_CATEGORIES = new Set(['Restaurants', 'Food', 'Nightlife', 'Event Planning & Services'])

export function displayCategories(categories: string[], limit?: number): string[] {
  const useful = categories.filter((c) => !GENERIC_CATEGORIES.has(c))
  return limit === undefined ? useful : useful.slice(0, limit)
}

// ---------- address and directions ----------

// "1234 Walnut St, Philadelphia, PA 19103" -> "1234 Walnut St"
export function streetAddress(fullAddress: string): string {
  return fullAddress.split(',')[0].trim()
}

// A plain Google Maps search link: no API key, opens in a new tab
export function directionsUrl(card: Pick<RestaurantCard, 'restaurant_name' | 'full_address'>): string {
  const query = `${card.restaurant_name}, ${card.full_address}`
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`
}

// ---------- which cards the reply talks about ----------

// Lowercase, straight apostrophes, no accents or punctuation, single spaces,
// so "Pat's King of Steaks" matches "pat’s king of steaks" in the reply
export function normalizeName(text: string): string {
  return text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[‘’`]/g, "'")
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9' ]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function isMentioned(normalizedReply: string, name: string): boolean {
  const normalized = normalizeName(name)
  if (!normalized) return false
  const candidates = [normalized]
  if (normalized.startsWith('the ')) candidates.push(normalized.slice(4)) // "The Dutch" written as "Dutch"
  // pad with spaces so "Pho" doesn't match inside "Phoebe's"
  const padded = ` ${normalizedReply} `
  return candidates.some((candidate) => padded.includes(` ${candidate} `))
}

// Cards the reply names come first (in the backend's relevance order); the rest go behind "Show N more"
export function splitByMention(
  reply: string,
  cards: RestaurantCard[],
): { mentioned: RestaurantCard[]; others: RestaurantCard[] } {
  const normalizedReply = normalizeName(reply)
  const mentioned: RestaurantCard[] = []
  const others: RestaurantCard[] = []
  for (const card of cards) {
    ;(isMentioned(normalizedReply, card.restaurant_name) ? mentioned : others).push(card)
  }
  return { mentioned, others }
}
