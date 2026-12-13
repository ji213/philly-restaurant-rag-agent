import type { ChatRequest, ChatResponse } from '../types'
import { postJson } from './client'

// A safety net, not the normal wait: a turn usually takes 3-10 s, but the backend's own
// timeouts and retries can stretch its worst case to about 140 s. Giving up earlier could
// show "failed" for a turn the backend went on to finish and save.
export const CHAT_TIMEOUT_MS = 150_000

export function sendChatMessage(request: ChatRequest, signal?: AbortSignal): Promise<ChatResponse> {
  return postJson<ChatResponse>('/api/chat', request, { timeoutMs: CHAT_TIMEOUT_MS, signal })
}
