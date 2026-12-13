import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

// Join class names, skipping falsy ones (clsx), and let later Tailwind classes win
// over earlier conflicting ones (twMerge): cn('px-2', isWide && 'px-4') -> 'px-4'
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}
