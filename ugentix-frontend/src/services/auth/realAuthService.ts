import { AuthError, type AuthErrorCode, type AuthUser } from '../../types/auth';
import { api, HttpError, setToken } from '../http';
import type { AuthService } from './authService';

interface AuthResponse { user: AuthUser; access_token: string }

function toAuthError(e: unknown): AuthError {
  if (e instanceof AuthError) return e;
  if (e instanceof HttpError) {
    const known: AuthErrorCode[] = ['invalid_credentials', 'email_taken', 'invalid_or_expired_token'];
    const code = (known as string[]).includes(e.error_code) ? (e.error_code as AuthErrorCode) : 'server_error';
    return new AuthError(code, e.message);
  }
  return new AuthError('server_error', 'Something went wrong.');
}

export const realAuthService: AuthService = {
  mode: 'real',

  async login(request) {
    try {
      const res = await api<AuthResponse>('/auth/login', { method: 'POST', body: request, auth: false });
      setToken(res.access_token, request.remember_me);
      return res.user;
    } catch (e) { throw toAuthError(e); }
  },

  async signup(request) {
    try {
      const res = await api<AuthResponse>('/auth/signup', { method: 'POST', body: request, auth: false });
      setToken(res.access_token, false);
      return res.user;
    } catch (e) { throw toAuthError(e); }
  },

  async requestPasswordReset(request) {
    try { await api('/auth/forgot-password', { method: 'POST', body: request, auth: false }); } catch (e) { throw toAuthError(e); }
  },

  async resetPassword(request) {
    try { await api('/auth/reset-password', { method: 'POST', body: request, auth: false }); } catch (e) { throw toAuthError(e); }
  },
};
