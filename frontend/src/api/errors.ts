import { ApiError } from './HttpClient'

/** The message to show a person for any thrown error. */
export function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
}
