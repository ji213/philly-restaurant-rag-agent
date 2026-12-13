import { PanelLeftClose, SquarePen, UtensilsCrossed } from 'lucide-react'
import { useChat } from '../../state/useChat'
import { Tip } from '../ui/tooltip'
import { ConversationItem } from './ConversationItem'

interface SidebarProps {
  onCollapse?: () => void // docked sidebar only
  onNavigate?: () => void // drawer only: close after picking something
}

export function Sidebar({ onCollapse, onNavigate }: SidebarProps) {
  const { conversations, state, newChat, select } = useChat()

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-3 pt-3 pb-2">
        <div className="flex items-center gap-2">
          <span className="flex size-7 items-center justify-center rounded-lg bg-accent text-white">
            <UtensilsCrossed className="size-4" aria-hidden />
          </span>
          <span className="text-sm font-semibold text-gray-900">Philly Restaurant Agent</span>
        </div>
        {onCollapse && (
          <Tip label="Close sidebar" side="right">
            <button
              type="button"
              onClick={onCollapse}
              aria-label="Close sidebar"
              className="rounded-md p-1.5 text-gray-500 hover:bg-gray-200/70 hover:text-gray-700"
            >
              <PanelLeftClose className="size-4" />
            </button>
          </Tip>
        )}
      </div>

      <div className="px-3 pb-2">
        <button
          type="button"
          onClick={() => {
            newChat()
            onNavigate?.()
          }}
          className="flex w-full items-center gap-2 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-700 shadow-xs hover:border-gray-300 hover:bg-gray-50"
        >
          <SquarePen className="size-4" aria-hidden />
          New chat
        </button>
      </div>

      <nav aria-label="Conversations" className="flex-1 overflow-y-auto px-2 pb-3">
        {conversations.length > 0 && <p className="px-2 pt-2 pb-1 text-xs font-medium text-gray-400">Recent</p>}
        <ul className="space-y-0.5">
          {conversations.map((conversation) => (
            <li key={conversation.id}>
              <ConversationItem
                conversation={conversation}
                active={conversation.id === state.activeId}
                onSelect={() => {
                  select(conversation.id)
                  onNavigate?.()
                }}
              />
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
