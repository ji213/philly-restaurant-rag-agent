import { useState } from 'react'
import { EXAMPLE_PROMPTS, greetingFor } from '../../lib/greeting'
import { Composer } from './Composer'
import { Disclaimer } from './Disclaimer'

interface EmptyStateProps {
  onSend: (text: string) => void
  autoFocus: boolean
}

// The first screen: greeting, a centered message box, and three example requests
export function EmptyState({ onSend, autoFocus }: EmptyStateProps) {
  // read the clock once when the screen appears (a function passed to useState runs only once)
  const [greeting] = useState(() => greetingFor(new Date()))

  return (
    <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-4 pb-[10vh]">
      <div className="w-full max-w-2xl">
        <h2 className="mb-6 text-center text-2xl font-semibold tracking-tight text-gray-900 sm:text-3xl">
          {greeting}. <span className="text-gray-400">Where should we eat?</span>
        </h2>

        <Composer placeholder="Ask about Philly food…" onSend={onSend} autoFocus={autoFocus} />

        <div className="mt-4 flex flex-wrap justify-center gap-2">
          {EXAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => onSend(prompt)}
              className="rounded-full border border-gray-200 px-3.5 py-1.5 text-sm text-gray-600 transition-colors hover:border-indigo-200 hover:bg-accent-soft hover:text-accent-ink"
            >
              {prompt}
            </button>
          ))}
        </div>

        <Disclaimer />
      </div>
    </div>
  )
}
