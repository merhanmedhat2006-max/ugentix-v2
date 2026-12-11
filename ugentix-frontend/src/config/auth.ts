export type AuthMode = 'mock' | 'real';

/**
 * Which authentication service the UI uses.
 * It is always "real": the UI talks to the backend, and there is no mock auth service in this build.
 */
export const AUTH_MODE: AuthMode = 'real';
