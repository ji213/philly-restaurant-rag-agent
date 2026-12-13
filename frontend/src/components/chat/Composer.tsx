import { ArrowUp } from 'lucide-react'
import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { cn } from '../../lib/cn'
import { MAX_MESSAGE_LENGTH } from '../../lib/text'

interface ComposerProps {
  placeholder: string
  onSend: (text: string) => void
  busy?: boolean // a reply is on its way: typing is fine, sending waits
  autoFocus?: boolean
}

const MAX_HEIGHT_PX = 200

export function Composer({ placeholder, onSend, busy = false, autoFocus = false }: ComposerProps) {
  const [text, setText] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const canSend = text.trim().length > 0 && !busy

  // grow with the text, up to MAX_HEIGHT_PX, then scroll. useLayoutEffect runs before the
  // browser paints, so the box never visibly jumps.
  useLayoutEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT_PX)}px`
  }, [text])

  function submit() {
    if (!canSend) return
    onSend(text)
    setText('')
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter adds a line. isComposing: don't send while an input method
    // (e.g. Japanese or Chinese typing) is still choosing characters.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit()
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    submit()
  }

  const nearLimit = text.length > MAX_MESSAGE_LENGTH - 100

  return (
    <form
      onSubmit={onSubmit}
      className="rounded-2xl border border-gray-300 bg-white p-2 pl-4 shadow-sm transition-colors focus-within:border-indigo-300 focus-within:shadow-md"
    >
      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder={placeholder}
          aria-label="Message"
          rows={1}
          maxLength={MAX_MESSAGE_LENGTH}
          autoFocus={autoFocus}
          className="max-h-[200px] flex-1 resize-none bg-transparent py-1.5 text-[15px] leading-6 text-gray-900 outline-none placeholder:text-gray-400 focus-visible:outline-none"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Send message"
          className={cn(
            'flex size-8 shrink-0 items-center justify-center rounded-full transition-colors',
            canSend ? 'bg-accent text-white hover:bg-accent-hover' : 'bg-gray-100 text-gray-400',
          )}
        >
          <ArrowUp className="size-4" />
        </button>
      </div>
      {nearLimit && (
        <p className={cn('pr-1 text-right text-xs', text.length >= MAX_MESSAGE_LENGTH ? 'text-red-600' : 'text-gray-400')}>
          {text.length}/{MAX_MESSAGE_LENGTH}
        </p>
      )}
    </form>
  )
}
