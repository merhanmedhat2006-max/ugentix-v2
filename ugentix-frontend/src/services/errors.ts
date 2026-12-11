import { ServiceError } from '../types/application';
import { HttpError } from './http';

/** Converts a backend error into the ServiceError the UI already understands. */
export function toServiceError(e: unknown): ServiceError {
  if (e instanceof ServiceError) return e;
  if (e instanceof HttpError) return new ServiceError(e.status === 404 ? 'not_found' : 'unknown', e.message);
  return new ServiceError('unknown', 'Something went wrong. Please try again.');
}

/** Wraps a call so every failure becomes a ServiceError. */
export async function call<T>(fn: () => Promise<T>): Promise<T> {
  try { return await fn(); } catch (e) { throw toServiceError(e); }
}
