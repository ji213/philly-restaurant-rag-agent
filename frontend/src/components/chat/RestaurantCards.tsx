import { ChevronDown, ChevronUp } from 'lucide-react'
import { useMemo, useState } from 'react'
import { splitByMention } from '../../lib/restaurants'
import type { RestaurantCard as Card } from '../../types'
import { RestaurantCard } from './RestaurantCard'

// Restaurants the reply talks about first; the rest behind "Show N more"
export function RestaurantCards({ reply, cards }: { reply: string; cards: Card[] }) {
  const { mentioned, others } = useMemo(() => splitByMention(reply, cards), [reply, cards])
  const [showAll, setShowAll] = useState(false)
  const visible = showAll ? [...mentioned, ...others] : mentioned

  return (
    <div className="mt-3">
      {visible.length > 0 && (
        <div className="grid gap-2.5 sm:grid-cols-2">
          {visible.map((card) => (
            <RestaurantCard key={card.business_id} card={card} />
          ))}
        </div>
      )}
      {others.length > 0 && (
        <button
          type="button"
          onClick={() => setShowAll((value) => !value)}
          aria-expanded={showAll}
          className="mt-2 inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-sm text-accent hover:bg-accent-soft"
        >
          {showAll ? <ChevronUp className="size-4" aria-hidden /> : <ChevronDown className="size-4" aria-hidden />}
          {showAll
            ? 'Show fewer'
            : mentioned.length > 0
              ? `Show ${others.length} more`
              : `Show ${others.length} ${others.length === 1 ? 'restaurant' : 'restaurants'}`}
        </button>
      )}
    </div>
  )
}
