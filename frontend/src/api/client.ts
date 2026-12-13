// The one place that talks HTTP. Every request goes through postJson, so timeouts,
// cancelling and error messages behave the same for every endpoint.

export type ApiErrorKind = 'http' | 'network' | 'timeout' | 'aborted'

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status?: number

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

// Pull a readable message out of a FastAPI error response.
// HTTPException sends {"detail": "text"}; validation errors (422) send {"detail": [{"msg": ...}, ...]}.
export async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body) {
      const { detail } = body as { detail: unknown }
      if (typeof detail === 'string') return detail
      if (Array.isArray(detail) && detail.length > 0) {
        return detail
          .map((item) => String((item as { msg?: unknown }).msg ?? '').replace(/^Value error, /, ''))
          .join(' ')
      }
    }
  } catch {
    // body wasn't JSON: fall through to the generic message
  }
  return `The server returned an error (${response.status}). Please try again.`
}

interface PostOptions {
  timeoutMs: number
  signal?: AbortSignal // the caller's cancel switch (used when a conversation is deleted)
}

// Decide why a request stopped: the caller cancelled it, it ran out of time, or the network failed
function classifyFailure(callerSignal: AbortSignal | undefined, timeoutSignal: AbortSignal): ApiError {
  if (callerSignal?.aborted) return new ApiError('aborted', 'The request was cancelled.')
  if (timeoutSignal.aborted) {
    return new ApiError('timeout', 'The server took too long to answer. Please try again.')
  }
  return new ApiError('network', "Couldn't reach the server. Check that the backend is running, then try again.")
}

export async function postJson<T>(path: string, body: unknown, { timeoutMs, signal }: PostOptions): Promise<T> {
  // fetch has no timeout of its own: AbortSignal.timeout gives it one, and AbortSignal.any
  // stops the request when either the timeout or the caller's signal fires
  const timeoutSignal = AbortSignal.timeout(timeoutMs)
  const combined = signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: combined,
    })
  } catch {
    throw classifyFailure(signal, timeoutSignal)
  }

  // unlike axios, fetch does not treat 4xx/5xx as failures: check it ourselves
  if (!response.ok) {
    throw new ApiError('http', await readErrorMessage(response), response.status)
  }

  try {
    return (await response.json()) as T
  } catch {
    if (combined.aborted) throw classifyFailure(signal, timeoutSignal)
    throw new ApiError('http', "The server's response couldn't be read. Please try again.", response.status)
  }
}
