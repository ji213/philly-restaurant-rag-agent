import { trimTitle } from '../lib/text'
import type { AssistantMessage, ChatState, Conversation, Message } from '../types'

// Every change to the conversations goes through this one pure function:
// (current state, action) -> next state. It never mutates, fetches or reads the clock:
// ids and timestamps arrive inside the actions, which is what makes it easy to unit test.

export type ChatAction =
  | { type: 'new_chat'; id: string; now: number }
  | { type: 'select'; id: string }
  | { type: 'send_started'; conversationId: string; messageId: string; content: string; now: number }
  | { type: 'send_succeeded'; conversationId: string; messageId: string; reply: AssistantMessage; now: number }
  | { type: 'send_failed'; conversationId: string; messageId: string; error: string }
  | { type: 'retry_started'; conversationId: string; messageId: string }
  | { type: 'title_received'; conversationId: string; title: string }
  | { type: 'rename'; conversationId: string; title: string }
  | { type: 'delete'; conversationId: string; newDraftId: string; now: number }

export function createDraft(id: string, now: number): Conversation {
  return {
    id,
    title: 'New chat',
    titleSource: 'first_message',
    messages: [],
    pending: false,
    createdAt: now,
    updatedAt: now,
  }
}

export function createInitialState(id: string, now: number): ChatState {
  return { conversations: { [id]: createDraft(id, now) }, order: [], activeId: id }
}

// A draft is a conversation with no messages yet: it exists only while it is open and is never listed
export function isDraft(conversation: Conversation): boolean {
  return conversation.messages.length === 0
}

// Conversations for the sidebar, in order
export function listedConversations(state: ChatState): Conversation[] {
  return state.order.map((id) => state.conversations[id]).filter(Boolean)
}

// ---------- small immutable helpers ----------

function withConversation(state: ChatState, conversation: Conversation): ChatState {
  return { ...state, conversations: { ...state.conversations, [conversation.id]: conversation } }
}

function withoutConversation(state: ChatState, id: string): ChatState {
  // "rest" is every entry except `id`; `_removed` is unused on purpose
  const { [id]: _removed, ...rest } = state.conversations
  void _removed
  return { ...state, conversations: rest, order: state.order.filter((x) => x !== id) }
}

function moveToFront(order: string[], id: string): string[] {
  return [id, ...order.filter((x) => x !== id)]
}

function updateMessage(messages: Message[], id: string, change: (m: Message) => Message): Message[] {
  return messages.map((m) => (m.id === id ? change(m) : m))
}

// Leaving an empty draft throws it away, so stray New chat clicks never pile up
function dropDraftIfLeaving(state: ChatState): ChatState {
  const active = state.conversations[state.activeId]
  return active && isDraft(active) ? withoutConversation(state, active.id) : state
}

// ---------- the reducer ----------

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case 'new_chat': {
      const active = state.conversations[state.activeId]
      if (active && isDraft(active)) return state // already on an empty chat
      const next = withConversation(state, createDraft(action.id, action.now))
      return { ...next, activeId: action.id }
    }

    case 'select': {
      if (action.id === state.activeId || !state.conversations[action.id]) return state
      return { ...dropDraftIfLeaving(state), activeId: action.id }
    }

    case 'send_started': {
      const conversation = state.conversations[action.conversationId]
      const content = action.content.trim()
      // one request at a time per conversation
      if (!conversation || conversation.pending || !content) return state

      const first = isDraft(conversation)
      const updated: Conversation = {
        ...conversation,
        messages: [...conversation.messages, { id: action.messageId, role: 'user', content, status: 'sending' }],
        pending: true,
        updatedAt: action.now,
        // the first message becomes the placeholder title, unless the user already renamed it
        title: first && conversation.titleSource === 'first_message' ? trimTitle(content) : conversation.title,
      }
      // the first message is what puts a conversation in the sidebar
      return { ...withConversation(state, updated), order: moveToFront(state.order, conversation.id) }
    }

    case 'send_succeeded': {
      const conversation = state.conversations[action.conversationId]
      if (!conversation) return state // deleted while the reply was on its way
      return withConversation(state, {
        ...conversation,
        messages: [
          ...updateMessage(conversation.messages, action.messageId, (m) =>
            m.role === 'user' ? { ...m, status: 'sent', error: undefined } : m,
          ),
          action.reply,
        ],
        pending: false,
        updatedAt: action.now,
      })
    }

    case 'send_failed': {
      const conversation = state.conversations[action.conversationId]
      if (!conversation) return state
      return withConversation(state, {
        ...conversation,
        messages: updateMessage(conversation.messages, action.messageId, (m) =>
          m.role === 'user' ? { ...m, status: 'failed', error: action.error } : m,
        ),
        pending: false,
      })
    }

    case 'retry_started': {
      const conversation = state.conversations[action.conversationId]
      if (!conversation || conversation.pending) return state
      const message = conversation.messages.find((m) => m.id === action.messageId)
      if (!message || message.role !== 'user' || message.status !== 'failed') return state
      return withConversation(state, {
        ...conversation,
        messages: updateMessage(conversation.messages, action.messageId, (m) =>
          m.role === 'user' ? { ...m, status: 'sending', error: undefined } : m,
        ),
        pending: true,
      })
    }

    case 'title_received': {
      const conversation = state.conversations[action.conversationId]
      const title = action.title.trim()
      // a rename always wins over the AI title
      if (!conversation || conversation.titleSource === 'user' || !title) return state
      return withConversation(state, { ...conversation, title, titleSource: 'ai' })
    }

    case 'rename': {
      const conversation = state.conversations[action.conversationId]
      const title = action.title.replace(/\s+/g, ' ').trim()
      if (!conversation || !title) return state // an empty rename is treated as cancel
      return withConversation(state, { ...conversation, title, titleSource: 'user' })
    }

    case 'delete': {
      if (!state.conversations[action.conversationId]) return state
      const next = withoutConversation(state, action.conversationId)
      if (action.conversationId !== state.activeId) return next
      // deleting the open conversation lands on a fresh empty chat
      return { ...withConversation(next, createDraft(action.newDraftId, action.now)), activeId: action.newDraftId }
    }
  }
}
