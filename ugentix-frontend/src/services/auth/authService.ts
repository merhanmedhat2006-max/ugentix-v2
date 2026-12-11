import type { AuthUser, ForgotPasswordRequest, LoginRequest, ResetPasswordRequest, SignupRequest } from '../../types/auth';

/** Contract the UI depends on. Mock and real implementations both satisfy it. */
export interface AuthService {
  /** Identifies the implementation so the UI can say clearly whether it is a demo. */
  readonly mode: 'mock' | 'real';
  login(request: LoginRequest): Promise<AuthUser>;
  signup(request: SignupRequest): Promise<AuthUser>;
  requestPasswordReset(request: ForgotPasswordRequest): Promise<void>;
  resetPassword(request: ResetPasswordRequest): Promise<void>;
}
