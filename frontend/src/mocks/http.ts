/** Error responses of the mock API, shaped like the backend's (see ErrorResponse / 422). */
import type { ErrorResponse, HTTPValidationError } from '@/api/types'

export class HttpError extends Error {
  constructor(
    readonly status: number,
    detail: string,
    readonly code: string | null = null,
  ) {
    super(detail)
  }

  /** 422s use FastAPI's validation shape, everything else `ErrorResponse`. */
  body(): ErrorResponse | HTTPValidationError {
    if (this.status === 422)
      return { detail: [{ loc: ['body'], msg: this.message, type: 'value_error' }] }
    return { detail: this.message, code: this.code }
  }
}

export function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}
