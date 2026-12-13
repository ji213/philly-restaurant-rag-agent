import type { TitleResponse } from '../types'
import { postJson } from './client'

// The backend allows 5 s plus one retry; anything slower isn't worth waiting for
export const TITLE_TIMEOUT_MS = 15_000

export async function fetchTitle(message: string, signal?: AbortSignal): Promise<string> {
  const { title } = await postJson<TitleResponse>('/api/title', { message }, { timeoutMs: TITLE_TIMEOUT_MS, signal })
  return title
}
