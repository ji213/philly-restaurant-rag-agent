import { useCallback, useMemo, useReducer, useRef, type ReactNode } from 'react'
import { sendChatMessage } from '../api/chat'
import { ApiError } from '../api/client'
import { fetchTitle } from '../api/title'
import { newId } from '../lib/ids'
import type { AssistantMessage, ChatResponse, Conversation } from '../types'
import { ChatContext, type ChatContextValue } from './chatContext'
import { chatReducer, createInitialState, listedConversations } from './chatReducer'

function toAssistantMessage(response: ChatResponse): AssistantMessage {
  return {
    id: newId(),
    role: 'assistant',
    content: response.reply,
    intent: response.intent,
    restaurants: response.restaurants,
    searchQuery: response.search_query,
    postalCodes: response.postal_codes,
  }
}

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
}

// Holds the conversations and does the side effects (requests); the reducer decides the state changes
export function ChatProvider({ children }: { children: ReactNode }) {
  // the third argument builds the first state once, instead of on every render
  const [state, dispatch] = useReducer(chatReducer, null, () => createInitialState(newId(), Date.now()))

  // One cancel switch per conversation, used only when it is deleted. A ref, not state:
  // changing it should never re-render anything.
  const controllers = useRef(new Map<string, AbortController>())

  const signalFor = useCallback((conversationId: string): AbortSignal => {
    let controller = controllers.current.get(conversationId)
    if (!controller) {
      controller = new AbortController()
      controllers.current.set(conversationId, controller)
    }
    return controller.signal
  }, [])

  // Send one message and record the outcome. The conversation id travels with the request,
  // so a reply that arrives after you switched chats still lands in the right conversation.
  const runTurn = useCallback(
    async (conversationId: string, messageId: string, content: string) => {
      try {
        const response = await sendChatMessage(
          { message: content, session_id: conversationId },
          signalFor(conversationId),
        )
        dispatch({
          type: 'send_succeeded',
          conversationId,
          messageId,
          reply: toAssistantMessage(response),
          now: Date.now(),
        })
      } catch (error) {
        if (error instanceof ApiError && error.kind === 'aborted') return // conversation was deleted
        dispatch({ type: 'send_failed', conversationId, messageId, error: errorText(error) })
      }
    },
    [signalFor],
  )

  // `conversation` is the caller's current copy, so this never reads stale state
  const send = useCallback(
    (conversation: Conversation, text: string) => {
      const content = text.trim()
      if (!content || conversation.pending) return

      const messageId = newId()
      dispatch({ type: 'send_started', conversationId: conversation.id, messageId, content, now: Date.now() })

      // first message: ask for a sidebar title at the same time as the reply
      if (conversation.messages.length === 0) {
        fetchTitle(content, signalFor(conversation.id))
          .then((title) => dispatch({ type: 'title_received', conversationId: conversation.id, title }))
          .catch(() => {
            // keep the trimmed first message as the title; not worth an error message
          })
      }

      void runTurn(conversation.id, messageId, content)
    },
    [runTurn, signalFor],
  )

  const retry = useCallback(
    (conversation: Conversation, messageId: string) => {
      const message = conversation.messages.find((m) => m.id === messageId)
      if (!message || message.role !== 'user' || message.status !== 'failed' || conversation.pending) return
      dispatch({ type: 'retry_started', conversationId: conversation.id, messageId })
      // the backend saved nothing for the failed turn, so sending the same text again is safe
      void runTurn(conversation.id, messageId, message.content)
    },
    [runTurn],
  )

  const newChat = useCallback(() => dispatch({ type: 'new_chat', id: newId(), now: Date.now() }), [])
  const select = useCallback((id: string) => dispatch({ type: 'select', id }), [])
  const rename = useCallback(
    (id: string, title: string) => dispatch({ type: 'rename', conversationId: id, title }),
    [],
  )

  const remove = useCallback((id: string) => {
    // cancel its reply and title requests, then forget it
    controllers.current.get(id)?.abort()
    controllers.current.delete(id)
    dispatch({ type: 'delete', conversationId: id, newDraftId: newId(), now: Date.now() })
  }, [])

  // useMemo keeps the same object between renders unless something in it changed,
  // so components reading the context don't re-render for nothing
  const value = useMemo<ChatContextValue>(
    () => ({
      state,
      active: state.conversations[state.activeId],
      conversations: listedConversations(state),
      send,
      retry,
      newChat,
      select,
      rename,
      remove,
    }),
    [state, send, retry, newChat, select, rename, remove],
  )

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}
