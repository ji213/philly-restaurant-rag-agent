import { describe, expect, it } from 'vitest'
import type { AssistantMessage, ChatState } from '../types'
import { chatReducer, createInitialState, isDraft, listedConversations, type ChatAction } from './chatReducer'

// Helpers: run several actions in a row, and build a reply
const run = (state: ChatState, ...actions: ChatAction[]) => actions.reduce(chatReducer, state)
const reply = (content = 'Try Pat’s.'): AssistantMessage => ({
  id: `r-${content}`,
  role: 'assistant',
  content,
  intent: 'search',
  restaurants: [],
  searchQuery: 'cheesesteak',
  postalCodes: [],
})
const start = (conversationId: string, messageId: string, content = 'cheesesteak'): ChatAction => ({
  type: 'send_started', conversationId, messageId, content, now: 2,
})
const succeed = (conversationId: string, messageId: string): ChatAction => ({
  type: 'send_succeeded', conversationId, messageId, reply: reply(), now: 3,
})

const fresh = () => createInitialState('a', 1)
// "a" has one finished turn and is listed
const withOneTurn = () => run(fresh(), start('a', 'm1'), succeed('a', 'm1'))

describe('starting out', () => {
  it('opens an empty draft that is not listed', () => {
    const state = fresh()
    expect(state.activeId).toBe('a')
    expect(isDraft(state.conversations.a)).toBe(true)
    expect(listedConversations(state)).toEqual([])
  })
})

describe('new_chat', () => {
  it('does nothing while the open chat is still empty', () => {
    const state = fresh()
    expect(chatReducer(state, { type: 'new_chat', id: 'b', now: 5 })).toBe(state)
  })

  it('opens a new draft after a conversation has messages, keeping the old one listed', () => {
    const state = run(withOneTurn(), { type: 'new_chat', id: 'b', now: 5 })
    expect(state.activeId).toBe('b')
    expect(isDraft(state.conversations.b)).toBe(true)
    expect(state.order).toEqual(['a'])
  })
})

describe('select', () => {
  it('switches to a listed conversation and throws away the empty draft it leaves', () => {
    const state = run(withOneTurn(), { type: 'new_chat', id: 'b', now: 5 }, { type: 'select', id: 'a' })
    expect(state.activeId).toBe('a')
    expect(state.conversations.b).toBeUndefined()
  })

  it('ignores unknown ids', () => {
    const state = withOneTurn()
    expect(chatReducer(state, { type: 'select', id: 'nope' })).toBe(state)
  })
})

describe('send_started', () => {
  it('lists the conversation on its first message and uses the message as a placeholder title', () => {
    const state = run(fresh(), start('a', 'm1', '  any cheap tacos near rittenhouse?  '))
    const a = state.conversations.a
    expect(state.order).toEqual(['a'])
    expect(a.title).toBe('Any cheap tacos near rittenhouse?')
    expect(a.titleSource).toBe('first_message')
    expect(a.pending).toBe(true)
    expect(a.messages).toEqual([{ id: 'm1', role: 'user', content: 'any cheap tacos near rittenhouse?', status: 'sending' }])
  })

  it('allows only one request at a time per conversation', () => {
    const state = run(fresh(), start('a', 'm1'))
    expect(chatReducer(state, start('a', 'm2'))).toBe(state)
  })

  it('ignores blank messages', () => {
    const state = fresh()
    expect(chatReducer(state, start('a', 'm1', '   '))).toBe(state)
  })

  it('moves the conversation to the top of the sidebar', () => {
    const state = run(
      withOneTurn(),
      { type: 'new_chat', id: 'b', now: 5 },
      start('b', 'm2'),
      succeed('b', 'm2'),
      { type: 'select', id: 'a' },
      start('a', 'm3'),
    )
    expect(state.order).toEqual(['a', 'b'])
  })

  it('does not change the title on later messages', () => {
    const state = run(withOneTurn(), start('a', 'm2', 'what about pizza'))
    expect(state.conversations.a.title).toBe('Cheesesteak')
  })
})

describe('replies', () => {
  it('adds the reply, marks the message sent and clears pending', () => {
    const a = withOneTurn().conversations.a
    expect(a.pending).toBe(false)
    expect(a.messages.map((m) => m.role)).toEqual(['user', 'assistant'])
    expect(a.messages[0]).toMatchObject({ status: 'sent' })
  })

  it('lands in its own conversation even when another one is open', () => {
    const state = run(
      fresh(),
      start('a', 'm1'),
      { type: 'new_chat', id: 'b', now: 5 }, // switch away while "a" is waiting
      succeed('a', 'm1'),
    )
    expect(state.activeId).toBe('b')
    expect(state.conversations.a.messages).toHaveLength(2)
    expect(state.conversations.b.messages).toHaveLength(0)
  })

  it('is ignored when the conversation was deleted', () => {
    const deleted = run(fresh(), start('a', 'm1'), { type: 'delete', conversationId: 'a', newDraftId: 'b', now: 4 })
    expect(chatReducer(deleted, succeed('a', 'm1'))).toBe(deleted)
  })
})

describe('failures and retry', () => {
  const failed = () =>
    run(fresh(), start('a', 'm1'), { type: 'send_failed', conversationId: 'a', messageId: 'm1', error: 'Server down' })

  it('marks only that message failed and clears pending', () => {
    const a = failed().conversations.a
    expect(a.pending).toBe(false)
    expect(a.messages[0]).toMatchObject({ status: 'failed', error: 'Server down' })
  })

  it('retry puts the same message back to sending', () => {
    const a = run(failed(), { type: 'retry_started', conversationId: 'a', messageId: 'm1' }).conversations.a
    expect(a.pending).toBe(true)
    expect(a.messages).toHaveLength(1)
    expect(a.messages[0]).toMatchObject({ status: 'sending', error: undefined })
  })

  it('retry is ignored for messages that did not fail', () => {
    const state = withOneTurn()
    expect(chatReducer(state, { type: 'retry_started', conversationId: 'a', messageId: 'm1' })).toBe(state)
  })
})

describe('titles and renaming', () => {
  it('replaces the placeholder with the AI title', () => {
    const a = run(withOneTurn(), { type: 'title_received', conversationId: 'a', title: 'Cheesesteak spots' })
      .conversations.a
    expect(a).toMatchObject({ title: 'Cheesesteak spots', titleSource: 'ai' })
  })

  it('never lets the AI title overwrite a rename', () => {
    const a = run(
      withOneTurn(),
      { type: 'rename', conversationId: 'a', title: 'My list' },
      { type: 'title_received', conversationId: 'a', title: 'Cheesesteak spots' },
    ).conversations.a
    expect(a).toMatchObject({ title: 'My list', titleSource: 'user' })
  })

  it('treats an empty rename as cancel', () => {
    const state = withOneTurn()
    expect(chatReducer(state, { type: 'rename', conversationId: 'a', title: '   ' })).toBe(state)
  })

  it('ignores a title for a deleted conversation', () => {
    const deleted = run(withOneTurn(), { type: 'delete', conversationId: 'a', newDraftId: 'b', now: 4 })
    expect(chatReducer(deleted, { type: 'title_received', conversationId: 'a', title: 'x' })).toBe(deleted)
  })
})

describe('delete', () => {
  it('deleting the open conversation lands on a new empty draft', () => {
    const state = run(withOneTurn(), { type: 'delete', conversationId: 'a', newDraftId: 'b', now: 4 })
    expect(state.conversations.a).toBeUndefined()
    expect(state.order).toEqual([])
    expect(state.activeId).toBe('b')
    expect(isDraft(state.conversations.b)).toBe(true)
  })

  it('deleting another conversation keeps the open one', () => {
    const state = run(
      withOneTurn(),
      { type: 'new_chat', id: 'b', now: 5 },
      start('b', 'm2'),
      { type: 'delete', conversationId: 'a', newDraftId: 'c', now: 6 },
    )
    expect(state.activeId).toBe('b')
    expect(state.order).toEqual(['b'])
    expect(state.conversations.c).toBeUndefined()
  })
})

describe('purity', () => {
  it('never mutates the previous state', () => {
    const before = withOneTurn()
    const snapshot = structuredClone(before)
    run(
      before,
      start('a', 'm2'),
      { type: 'rename', conversationId: 'a', title: 'x' },
      { type: 'delete', conversationId: 'a', newDraftId: 'z', now: 9 },
    )
    expect(before).toEqual(snapshot)
  })
})
