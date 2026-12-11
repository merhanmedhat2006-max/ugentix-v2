import { api } from '../http';

/** One provider as the manager sees it right now. Never carries a key: only whether one is present. */
export interface ProviderHealth {
  provider: string;
  state: string;
  available: boolean;
  consecutive_failures: number;
  cooldown_remaining_s: number;
  circuit_opens: number;
  calls: number;
  successes: number;
  failures: number;
  rate_limit_hits: number;
  quota_hits: number;
  last_error_kind: string;
  last_error: string;
  last_success_at: string;
  last_failure_at: string;
}

export interface ProviderRow {
  provider: string;
  configured: boolean;
  model: string;
  base_url: string;
  capabilities: Record<string, boolean>;
  reason: string;
  health: ProviderHealth;
}

export interface ProviderEvent {
  at: string;
  kind: string;
  provider: string;
  to_provider: string;
  reason: string;
  detail: Record<string, unknown>;
}

export interface CostRow {
  provider: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
  models: string[];
}

export interface EngineProviders {
  primary: string;
  fallback: string;
  active_provider: string;
  active_model: string;
  available: boolean;
  degraded: boolean;
  switches: number;
  recoveries: number;
  retries: number;
  exhausted_calls: number;
  providers: ProviderRow[];
  events: ProviderEvent[];
  cost: { total_cost_usd: number | null; note: string; by_provider: CostRow[]; priced: boolean };
  settings: Record<string, number | string>;
}

export interface EngineInfo {
  engine_mode: string;
  allow_private_targets: boolean;
  llm: {
    mode: 'llm' | 'rule_based';
    provider: string;
    model: string;
    analysis_model: string;
    reason: string;
    max_calls: number;
    failover: {
      enabled: boolean;
      primary: string;
      fallback: string;
      active_provider: string;
      active_model: string;
      available: boolean;
      degraded: boolean;
    };
  };
}

export const engineService = {
  /** Null when the backend cannot be reached: the UI then shows nothing rather than a guess. */
  async getInfo(): Promise<EngineInfo | null> {
    try {
      return await api<EngineInfo>('/engine/info', { auth: false });
    } catch {
      return null;
    }
  },

  /** Live provider health, cooldowns, breaker counts, switches and cost. */
  async getProviders(): Promise<EngineProviders> {
    return api<EngineProviders>('/engine/providers', { auth: false });
  },

  /** Close every open circuit and clear the event log. */
  async resetProviders(): Promise<void> {
    await api<void>('/engine/providers/reset', { method: 'POST', auth: false });
  },
};
