import { Menu, PanelLeftOpen, SquarePen } from 'lucide-react'
import { DESKTOP_QUERY, useMediaQuery } from '../../hooks/useMediaQuery'
import { isDraft } from '../../state/chatReducer'
import { useChat } from '../../state/useChat'
import { Tip } from '../ui/tooltip'
import { Composer } from './Composer'
import { Disclaimer } from './Disclaimer'
import { EmptyState } from './EmptyState'
import { MessageList } from './MessageList'

interface ChatViewProps {
  sidebarVisible: boolean
  onOpenSidebar: () => void
}

const iconButton = 'rounded-md p-1.5 text-gray-500 hover:bg-gray-100 hover:text-gray-700'

export function ChatView({ sidebarVisible, onOpenSidebar }: ChatViewProps) {
  const { active, conversations, send, newChat } = useChat()
  const isDesktop = useMediaQuery(DESKTOP_QUERY)
  const empty = isDraft(active)

  return (
    <>
      <header className="flex h-12 shrink-0 items-center gap-1 px-3">
        {/* once there is something to show, the sidebar can be opened from here when it isn't visible */}
        {!sidebarVisible && conversations.length > 0 && (
          <Tip label="Open sidebar">
            <button type="button" onClick={onOpenSidebar} aria-label="Open sidebar" className={iconButton}>
              {isDesktop ? <PanelLeftOpen className="size-4" /> : <Menu className="size-4" />}
            </button>
          </Tip>
        )}
        {!sidebarVisible && !empty && (
          <Tip label="New chat">
            <button type="button" onClick={newChat} aria-label="New chat" className={iconButton}>
              <SquarePen className="size-4" />
            </button>
          </Tip>
        )}
        {!empty && <h1 className="ml-1 truncate text-sm font-medium text-gray-700">{active.title}</h1>}
      </header>

      {empty ? (
        // key: a fresh composer (empty text) for every new chat
        <EmptyState key={active.id} onSend={(text) => send(active, text)} autoFocus={isDesktop} />
      ) : (
        <>
          <MessageList key={active.id} conversation={active} />
          <div className="mx-auto w-full max-w-3xl px-4 pb-3">
            <Composer
              key={active.id}
              placeholder="Ask a follow-up…"
              busy={active.pending}
              onSend={(text) => send(active, text)}
              autoFocus={isDesktop}
            />
            <Disclaimer />
          </div>
        </>
      )}
    </>
  )
}
