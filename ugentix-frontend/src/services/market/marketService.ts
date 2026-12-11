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

export interface StoreAnalysis {
  application_id: string;
  application_name: string;
  target_url: string;
  run_id: string | null;
  run_status: string | null;
  audit_findings: { issue_id: string; type: string; severity: string; description: string; page_url: string; code: string }[];
  market: { status: string; markdown: string; synthesis?: string | null; sources: MarketSource[]; notes: string[]; generated_at: string };
}

export interface MarketCapabilities {
  text: string;
  data: Record<string, unknown>;
}

export const marketService = {
  storeAnalysis: (applicationId: string) => call(() => api<StoreAnalysis>(`/market/store/${encodeURIComponent(applicationId)}`)),
  capabilities: () => call(() => api<MarketCapabilities>('/market/capabilities')),
  research: (body: { query: string; product: string; max_sources: number }) =>
    call(() => api<MarketResearch>('/market/research', { method: 'POST', body })),
};
