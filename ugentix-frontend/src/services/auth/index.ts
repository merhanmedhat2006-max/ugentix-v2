import type { AuthService } from './authService';
import { realAuthService } from './realAuthService';

export type { AuthService } from './authService';

/** The UI always talks to the backend: there is no mock auth service in this build. */
export const authService: AuthService = realAuthService;

export function getAuthErrorMessage(error: unknown): string {
  const code = (error as { code?: string } | null)?.code;
  switch (code) {
    case 'invalid_credentials': return 'The email or password is not correct. Check them and try again.';
    case 'email_taken': return 'An account with this email already exists. Try logging in instead.';
    case 'invalid_or_expired_token': return 'This reset link is invalid or has expired. Request a new one.';
    case 'not_available': return 'Authentication is not available right now. Try again in a moment.';
    default: return 'Something went wrong. Please try again.';
  }
}
