import { useEffect, useState } from 'react'
import { AssistantAvatar } from './AssistantMessage'

const SLOW_AFTER_MS = 15_000

// "Searching reviews…" while a reply is on its way; a gentle note if it takes unusually long
export function ThinkingIndicator() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => clearTimeout(timer) // stop the timer if the reply arrives first
  }, [])

  return (
    <div className="flex gap-3" role="status" aria-live="polite">
      <AssistantAvatar />
      <div className="flex items-center gap-2 pt-0.5 text-[15px] text-gray-500">
        <span className="flex gap-1" aria-hidden>
          {[0, 150, 300].map((delay) => (
            <span
              key={delay}
              className="size-1.5 animate-bounce rounded-full bg-indigo-400"
              style={{ animationDelay: `${delay}ms` }}
            />
          ))}
        </span>
        {slow ? 'Still working, this is taking longer than usual…' : 'Searching reviews…'}
      </div>
    </div>
  )
}
