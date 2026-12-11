/** What this installation needs to run a test: a real browser, and whether it can run one right now. */
import { api } from './http';

export interface Capabilities {
  browser: {
    available: boolean;
    reason: string;
    reason_ar?: string;
    install_commands: string[];
    message?: string;
    message_ar?: string;
  };
  /** True only when a test can actually run here. There is no degraded mode. */
  can_run: boolean;
  engine: 'browser' | null;
}

export const capabilityService = {
  get: () => api<Capabilities>('/capabilities'),
};
