import { useCallback, useSyncExternalStore } from 'react'

// true while a CSS media query matches, e.g. useMediaQuery('(min-width: 1024px)').
// useSyncExternalStore is React's built-in way to read a value that lives outside React
// (here, the browser window) and re-render when it changes.
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    [query],
  )
  return useSyncExternalStore(subscribe, () => window.matchMedia(query).matches)
}

export const DESKTOP_QUERY = '(min-width: 1024px)' // Tailwind's lg breakpoint
