import { MapIcon, Star } from 'lucide-react'
import { useState } from 'react'
import { knownFeatures } from '../../lib/features'
import { directionsUrl, displayCategories, priceLevel, streetAddress } from '../../lib/restaurants'
import { cn } from '../../lib/cn'
import type { RestaurantCard as Card } from '../../types'

export function RestaurantCard({ card }: { card: Card }) {
  const [expanded, setExpanded] = useState(false)
  const price = priceLevel(card.features)
  const categories = displayCategories(card.categories, expanded ? undefined : 3)
  const features = knownFeatures(card.features, expanded ? undefined : 3)
  const reviews = expanded ? card.reviews : card.reviews.slice(0, 1)

  return (
    <article
      className={cn(
        'flex flex-col rounded-xl border bg-white text-sm transition-colors',
        expanded ? 'border-indigo-300 ring-1 ring-indigo-100 sm:col-span-2' : 'border-gray-200 hover:border-gray-300',
      )}
    >
      {/* the whole body is one button: click (or Enter/Space) to expand in place */}
      <button
        type="button"
        onClick={() => setExpanded((value) => !value)}
        aria-expanded={expanded}
        className="flex flex-1 flex-col gap-1.5 rounded-xl p-3.5 pb-2 text-left"
      >
        <span className="flex items-start justify-between gap-2">
          <span className="font-medium text-gray-900">{card.restaurant_name}</span>
          <span className="flex shrink-0 items-center gap-0.5 text-gray-700">
            <Star className="size-3.5 fill-star text-star" aria-hidden />
            <span className="sr-only">Rating </span>
            {card.stars_business.toFixed(1)}
          </span>
        </span>

        <span className="flex flex-wrap items-center gap-x-1.5 text-gray-500">
          {price && <span>{price}</span>}
          {price && categories.length > 0 && <span aria-hidden>·</span>}
          {categories.length > 0 && <span>{categories.join(', ')}</span>}
        </span>

        <span className="text-gray-500">
          {streetAddress(card.full_address)} · {card.postal_code}
        </span>

        {features.length > 0 && (
          <span className={cn('flex flex-wrap gap-x-3 gap-y-1 text-gray-500', !expanded && 'gap-x-2')}>
            {features.map(({ flag, label, icon: Icon }) => (
              <span key={flag} className="inline-flex items-center gap-1" title={label}>
                <Icon className="size-3.5" aria-hidden />
                {/* compact view: icons only (label for screen readers); expanded: icons with labels */}
                <span className={expanded ? 'text-xs' : 'sr-only'}>{label}</span>
              </span>
            ))}
          </span>
        )}

        {reviews.map((review, i) => (
          <span
            key={i}
            className={cn(
              'mt-1 block border-l-2 border-gray-200 pl-2.5 leading-relaxed text-gray-600',
              !expanded && 'line-clamp-3',
            )}
          >
            “{review}”
          </span>
        ))}
      </button>

      <div className="flex items-center justify-between px-3.5 pb-2.5">
        <a
          href={directionsUrl(card)}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 rounded-md text-xs text-accent hover:underline"
        >
          <MapIcon className="size-3.5" aria-hidden /> Directions
        </a>
        <span className="text-xs text-gray-400" aria-hidden>
          {expanded ? 'Less' : card.reviews.length > 1 ? `${card.reviews.length} reviews` : 'More'}
        </span>
      </div>
    </article>
  )
}
