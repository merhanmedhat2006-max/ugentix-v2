/**
 * Draft authentication data shapes (snake_case like INTERFACES.md).
 * INTERFACES.md does not define authentication yet, so these are frontend proposals only
 * and must be replaced by the agreed contract when the backend team defines it.
 */
export interface LoginRequest {
  email: string;
  password: string;
  remember_me: boolean;
}

export interface SignupRequest {
  full_name: string;
  email: string;
  password: string;
  terms_accepted: boolean;
  invite_code?: string;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface ResetPasswordRequest {
  reset_token: string;
  new_password: string;
}

export interface AuthUser {
  full_name: string;
  email: string;
}

export type AuthErrorCode =
  | 'invalid_credentials'
  | 'email_taken'
  | 'invalid_or_expired_token'
  | 'server_error'
  | 'not_available';

export class AuthError extends Error {
  code: AuthErrorCode;
  constructor(code: AuthErrorCode, message: string) {
    super(message);
    this.name = 'AuthError';
    this.code = code;
  }
}
