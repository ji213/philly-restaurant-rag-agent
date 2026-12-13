import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, postJson, readErrorMessage } from './client'

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

afterEach(() => {
  vi.unstubAllGlobals()
})

// Fake fetch: return a response, or throw, or wait until the request is aborted
function stubFetch(behaviour: 'hang' | Response | Error) {
  const fake = vi.fn((_url: string, init?: RequestInit) => {
    if (behaviour instanceof Response) return Promise.resolve(behaviour)
    if (behaviour instanceof Error) return Promise.reject(behaviour)
    return new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
    })
  })
  vi.stubGlobal('fetch', fake)
  return fake
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError)
    return error as ApiError
  }
  throw new Error('expected the request to fail')
}

describe('readErrorMessage', () => {
  it('reads FastAPI string and validation errors', async () => {
    expect(await readErrorMessage(json({ detail: 'OpenAI is down' }, 502))).toBe('OpenAI is down')
    expect(await readErrorMessage(json({ detail: [{ msg: "Value error, Please enter what you're looking for." }] }, 422)))
      .toBe("Please enter what you're looking for.")
    expect(await readErrorMessage(new Response('oops', { status: 500 }))).toBe(
      'The server returned an error (500). Please try again.',
    )
  })
})

describe('postJson', () => {
  it('posts JSON and returns the parsed body', async () => {
    const fake = stubFetch(json({ title: 'Tacos' }))
    expect(await postJson('/api/title', { message: 'tacos' }, { timeoutMs: 1000 })).toEqual({ title: 'Tacos' })
    const [url, init] = fake.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/title')
    expect(init).toMatchObject({ method: 'POST', body: '{"message":"tacos"}' })
  })

  it('turns 4xx/5xx into an http error with the server message', async () => {
    stubFetch(json({ detail: 'The OpenAI service is unavailable right now.' }, 502))
    const error = await failure(postJson('/x', {}, { timeoutMs: 1000 }))
    expect(error).toMatchObject({ kind: 'http', status: 502, message: 'The OpenAI service is unavailable right now.' })
  })

  it('reports a network error when the server is unreachable', async () => {
    stubFetch(new TypeError('Failed to fetch'))
    expect((await failure(postJson('/x', {}, { timeoutMs: 1000 }))).kind).toBe('network')
  })

  it('times out', async () => {
    stubFetch('hang')
    expect((await failure(postJson('/x', {}, { timeoutMs: 20 }))).kind).toBe('timeout')
  })

  it('reports a cancel separately, so a deleted conversation shows no error', async () => {
    stubFetch('hang')
    const controller = new AbortController()
    const pending = postJson('/x', {}, { timeoutMs: 10_000, signal: controller.signal })
    controller.abort()
    expect((await failure(pending)).kind).toBe('aborted')
  })
})
