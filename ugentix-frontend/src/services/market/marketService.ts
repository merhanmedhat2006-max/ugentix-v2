import { api } from '../http';
import { call } from '../errors';

/** One numbered source of a market report, with the tier the pipeline gave it. */
export interface MarketSource {
  number: number;
  url: string;
  tier: string;
  tier_label: string;
  retrieved_at: string;
  verified: number;
  inferred: number;
  quality_note: string;
  line: string;
}

export interface MarketResearch {
  status: string;
  generated_at: string;
  queries: string[];
  markdown: string;
  sources: MarketSource[];
  notes: string[];
  verified_share: number;
  summary_lines: string[];
}

export interface MarketCapabilities {
  text: string;
  data: Record<string, unknown>;
}

export const marketService = {
  capabilities: () => call(() => api<MarketCapabilities>('/market/capabilities')),
  research: (body: { query: string; product: string; max_sources: number }) =>
    call(() => api<MarketResearch>('/market/research', { method: 'POST', body })),
};
