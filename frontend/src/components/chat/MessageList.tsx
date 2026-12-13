import { ArrowDown } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useChat } from '../../state/useChat'
import type { Conversation } from '../../types'
import { AssistantMessage } from './AssistantMessage'
import { ThinkingIndicator } from './ThinkingIndicator'
import { UserMessage } from './UserMessage'

const NEAR_BOTTOM_PX = 120

export function MessageList({ conversation }: { conversation: Conversation }) {
  const { retry } = useChat()
  const scrollRef = useRef<HTMLDivElement>(null)
  const [atBottom, setAtBottom] = useState(true)
  const { messages, pending } = conversation
  const last = messages[messages.length - 1]

  // Opening a conversation: start at the latest message (no animation)
  useLayoutEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [])

  // New content: follow it if you were already near the bottom, or if you just sent it.
  // If you scrolled up to read, stay put and show "Jump to latest" instead.
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const distance = el.scrollHeight - el.scrollTop - el.clientHeight
    const youJustSent = last?.role === 'user'
    if (youJustSent || distance < NEAR_BOTTOM_PX * 3) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
    }
  }, [messages.length, pending, last?.role])

  function onScroll() {
    const el = scrollRef.current
    if (el) setAtBottom(el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_PX)
  }

  return (
    <div className="relative min-h-0 flex-1">
      <div ref={scrollRef} onScroll={onScroll} className="h-full overflow-y-auto">
        <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 pt-4 pb-8">
          {messages.map((message) =>
            message.role === 'user' ? (
              <UserMessage
                key={message.id}
                message={message}
                onRetry={() => retry(conversation, message.id)}
                canRetry={!pending}
              />
            ) : (
              <AssistantMessage key={message.id} message={message} />
            ),
          )}
          {pending && <ThinkingIndicator />}
        </div>
      </div>

      {!atBottom && (
        <button
          type="button"
          onClick={() => scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })}
          className="absolute bottom-3 left-1/2 flex -translate-x-1/2 items-center gap-1 rounded-full border border-gray-200 bg-white px-3 py-1 text-xs text-gray-600 shadow-md hover:bg-gray-50"
        >
          <ArrowDown className="size-3.5" aria-hidden /> Jump to latest
        </button>
      )}
    </div>
  )
}
