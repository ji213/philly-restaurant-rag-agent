// First-screen greeting, by the browser's local time

export function greetingFor(date: Date): string {
  const hour = date.getHours()
  if (hour >= 5 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 17) return 'Good afternoon'
  return 'Good evening'
}

// The three best-scoring requests from the MIN_MATCH_SCORE calibration run, worded exactly as tested
export const EXAMPLE_PROMPTS = ['Bakery with good pastries', 'Cheesesteak', 'Coffee shop to work from'] as const
