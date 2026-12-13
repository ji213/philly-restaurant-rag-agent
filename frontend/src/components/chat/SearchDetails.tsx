import { MapPin, Search } from 'lucide-react'
import { neighborhoodLabel } from '../../lib/neighborhoods'
import { Tip } from '../ui/tooltip'

const chip = 'inline-flex max-w-full items-center gap-1 rounded-full px-2.5 py-0.5 text-xs'

// What the router actually searched, so users (and you, while testing) can see how a message was understood
export function SearchDetails({ query, postalCodes }: { query: string; postalCodes: string[] }) {
  return (
    <div className="mb-2 flex flex-wrap gap-1.5">
      <span className={`${chip} bg-accent-soft text-accent-ink`}>
        <Search className="size-3 shrink-0" aria-hidden />
        <span className="sr-only">Searched for </span>
        <span className="truncate">{query}</span>
      </span>
      {postalCodes.length > 0 && (
        <Tip label={`Zip codes: ${postalCodes.join(', ')}`}>
          {/* tabIndex makes the chip focusable, so the tooltip works from the keyboard too */}
          <span tabIndex={0} className={`${chip} cursor-default bg-place-soft text-place-ink`}>
            <MapPin className="size-3 shrink-0" aria-hidden />
            <span className="sr-only">Near </span>
            <span className="truncate">{neighborhoodLabel(postalCodes)}</span>
          </span>
        </Tip>
      )}
    </div>
  )
}
