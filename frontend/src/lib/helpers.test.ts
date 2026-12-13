import { describe, expect, it } from 'vitest'
import type { RestaurantCard } from '../types'
import { knownFeatures } from './features'
import { greetingFor } from './greeting'
import { newId } from './ids'
import { neighborhoodLabel } from './neighborhoods'
import { directionsUrl, displayCategories, priceLevel, splitByMention, streetAddress } from './restaurants'
import { trimTitle, truncateAtWord } from './text'

const card = (name: string): RestaurantCard => ({
  business_id: name,
  restaurant_name: name,
  full_address: '1 Main St, Philadelphia, PA 19103',
  postal_code: '19103',
  stars_business: 4,
  categories: [],
  features: [],
  reviews: [],
  score: 0.7,
  matched_review_count: 1,
})

describe('text', () => {
  it('cuts at a word boundary with an ellipsis', () => {
    expect(truncateAtWord('short', 10)).toBe('short')
    expect(truncateAtWord('the quick brown fox jumps', 12)).toBe('the quick…')
  })

  it('makes a one-line, capitalized placeholder title', () => {
    expect(trimTitle('  any cheap\n tacos? ')).toBe('Any cheap tacos?')
    // the only space is too early to cut at, so it cuts at the limit instead of leaving one short word
    expect(trimTitle('a'.repeat(5) + ' ' + 'b'.repeat(60))).toBe('Aaaaa ' + 'b'.repeat(34) + '…')
    expect(trimTitle('best cheesesteak spots in south philly open late')).toBe('Best cheesesteak spots in south philly…')
    expect(trimTitle('   ')).toBe('New chat')
  })
})

describe('greeting', () => {
  it.each([
    [4, 'Good evening'],
    [5, 'Good morning'],
    [11, 'Good morning'],
    [12, 'Good afternoon'],
    [16, 'Good afternoon'],
    [17, 'Good evening'],
    [23, 'Good evening'],
  ])('at %i:00 says %s', (hour, expected) => {
    expect(greetingFor(new Date(2026, 11, 13, hour, 30))).toBe(expected)
  })
})

describe('ids', () => {
  it('makes unique UUID v4 strings the backend accepts', () => {
    const v4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
    const a = newId()
    expect(a).toMatch(v4)
    expect(newId()).not.toBe(a)
  })
})

describe('restaurant details', () => {
  it('turns the price flag into dollar signs', () => {
    expect(priceLevel(['TakeOut', 'PriceRange2_2'])).toBe('$$')
    expect(priceLevel(['TakeOut'])).toBeNull()
  })

  it('drops generic categories and limits the rest', () => {
    expect(displayCategories(['Restaurants', 'Mexican', 'Food', 'Tacos', 'Bars'], 2)).toEqual(['Mexican', 'Tacos'])
  })

  it('shortens the address and builds a maps link', () => {
    expect(streetAddress('1234 Walnut St, Philadelphia, PA 19103')).toBe('1234 Walnut St')
    expect(directionsUrl({ restaurant_name: "Pat's", full_address: '1 Main St' })).toBe(
      'https://www.google.com/maps/search/?api=1&query=Pat\'s%2C%201%20Main%20St',
    )
  })

  it('lists known features in priority order', () => {
    const flags = ['WiFi_free', 'TakeOut', 'Unknown', 'OutdoorSeating', 'GoodForGroups']
    expect(knownFeatures(flags, 3).map((f) => f.label)).toEqual(['Outdoor seating', 'Takeout', 'Good for groups'])
    expect(knownFeatures(flags)).toHaveLength(4)
  })
})

describe('neighborhoods', () => {
  it('names zips, keeps unknown ones as numbers, and removes duplicates', () => {
    expect(neighborhoodLabel(['19103', '19125'])).toBe('Rittenhouse, Fishtown')
    expect(neighborhoodLabel(['19103', '19999', '19103'])).toBe('Rittenhouse, 19999')
    expect(neighborhoodLabel([])).toBe('')
  })
})

describe('splitByMention', () => {
  const cards = [card("Pat's King of Steaks"), card('The Dutch'), card('Pho'), card('Café La Maude')]

  it('puts restaurants named in the reply first, in their original order', () => {
    const reply = "Try **The Dutch** for brunch, or Pat’s King of Steaks if you're craving a cheesesteak. Cafe la Maude too."
    const { mentioned, others } = splitByMention(reply, cards)
    expect(mentioned.map((c) => c.restaurant_name)).toEqual(["Pat's King of Steaks", 'The Dutch', 'Café La Maude'])
    expect(others.map((c) => c.restaurant_name)).toEqual(['Pho'])
  })

  it('matches names without a leading "The" and whole words only', () => {
    const { mentioned } = splitByMention('Dutch is great. Phoebe’s is not on the list.', cards)
    expect(mentioned.map((c) => c.restaurant_name)).toEqual(['The Dutch'])
  })

  it('puts everything in "others" when the reply names nothing', () => {
    const { mentioned, others } = splitByMention('Nothing really fits that.', cards)
    expect(mentioned).toEqual([])
    expect(others).toHaveLength(4)
  })
})
