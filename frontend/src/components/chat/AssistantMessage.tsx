import { Check, Copy, UtensilsCrossed } from 'lucide-react'
import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import type { AssistantMessage as AssistantMessageType } from '../../types'
import { RestaurantCards } from './RestaurantCards'
import { SearchDetails } from './SearchDetails'

// Typography plugin classes, tuned for chat: comfortable size and spacing, medium-weight bold, indigo links
const PROSE = [
  'prose prose-gray max-w-none text-[15px] leading-[1.65] text-gray-800',
  'prose-p:my-2 prose-ul:my-2 prose-ol:my-2 prose-li:my-0.5',
  'prose-strong:font-semibold prose-strong:text-gray-900',
  'prose-a:text-accent prose-a:no-underline hover:prose-a:underline',
  'prose-headings:text-gray-900 prose-h3:text-base',
].join(' ')

export function AssistantAvatar() {
  return (
    <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent-ink">
      <UtensilsCrossed className="size-3.5" aria-hidden />
    </span>
  )
}

export function AssistantMessage({ message }: { message: AssistantMessageType }) {
  const searched = message.intent === 'search' && Boolean(message.searchQuery)

  return (
    <div className="flex gap-3">
      <AssistantAvatar />
      <div className="min-w-0 flex-1">
        {searched && <SearchDetails query={message.searchQuery!} postalCodes={message.postalCodes} />}

        <div className={PROSE}>
          <ReactMarkdown
            components={{
              // links from the model open in a new tab
              a: ({ href, children }) => (
                <a href={href} target="_blank" rel="noopener noreferrer">
                  {children}
                </a>
              ),
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>

        {message.restaurants.length > 0 && <RestaurantCards reply={message.content} cards={message.restaurants} />}

        <CopyButton text={message.content} />
      </div>
    </div>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const timer = setTimeout(() => setCopied(false), 1500)
    return () => clearTimeout(timer)
  }, [copied])

  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
    } catch {
      // clipboard blocked (e.g. not https on a phone): nothing useful to show
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? 'Copied' : 'Copy reply'}
      className="mt-2 inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-gray-400 hover:bg-gray-100 hover:text-gray-600"
    >
      {copied ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
      {copied ? 'Copied' : 'Copy'}
    </button>
  )
}
