import { createContext } from 'react'
import type { ChatState, Conversation } from '../types'

// What components get from useChat(). Kept in its own file so ChatProvider.tsx only exports a
// component (React's fast refresh can then keep component state while you edit).
export interface ChatContextValue {
  state: ChatState
  active: Conversation // the conversation on screen (may be an empty draft)
  conversations: Conversation[] // the sidebar list, most recent first
  send: (conversation: Conversation, text: string) => void
  retry: (conversation: Conversation, messageId: string) => void
  newChat: () => void
  select: (id: string) => void
  rename: (id: string, title: string) => void
  remove: (id: string) => void
}

export const ChatContext = createContext<ChatContextValue | null>(null)
