/**
 * Pricing configuration. Pricing is NOT finalized.
 * Everything here is placeholder content: edit this file only. When real pricing is approved,
 * set `finalized` to true and replace the prices and limits; the UI hides the placeholder labels.
 */
export type PlanId = 'free' | 'pro' | 'team';

export interface Plan {
  id: PlanId;
  name: string;
  tagline: string;
  /** Price per billing period in `currency`. null shows "Contact us" style text via `priceLabel`. */
  price: number | null;
  priceLabel?: string;
  highlighted?: boolean;
  highlights: string[];
  limitations: string[];
}

export const PRICING_CONFIG = {
  finalized: false,
  currency: 'USD',
  currencySymbol: '$',
  period: 'month',
  plans: [
    {
      id: 'free', name: 'Free', tagline: 'Try UGENTIX on a small scale.', price: 0,
      highlights: ['Submit an application URL', 'Configure a test', 'Receive a testing report'],
      limitations: ['Limited agent selection (to be defined)', 'Lowest simulation limit (to be defined)', 'No team collaboration'],
    },
    {
      id: 'pro', name: 'Pro', tagline: 'For individuals who test regularly.', price: 29, highlighted: true,
      highlights: ['All four AI agents', 'Higher simulation limit (to be defined)', 'Testing reports'],
      limitations: ['Single user', 'Simulation limit still applies (to be defined)'],
    },
    {
      id: 'team', name: 'Team', tagline: 'For teams that test together.', price: 99,
      highlights: ['All four AI agents', 'Highest simulation limit (to be defined)', 'Team collaboration (planned)'],
      limitations: ['Simulation limit still applies (to be defined)', 'Collaboration features are planned, not available'],
    },
  ] as Plan[],
};

export type CellValue = boolean | string;

export interface ComparisonRow {
  feature: string;
  values: Record<PlanId, CellValue>;
}

/** true = included, false = not included, string = shown as text. */
export const COMPARISON_ROWS: ComparisonRow[] = [
  { feature: 'Application URL submission', values: { free: true, pro: true, team: true } },
  { feature: 'Test configuration', values: { free: true, pro: true, team: true } },
  { feature: 'AI agents', values: { free: 'Limited selection (TBD)', pro: 'All four agents', team: 'All four agents' } },
  { feature: 'Simulations per month', values: { free: 'To be defined', pro: 'Higher limit (TBD)', team: 'Highest limit (TBD)' } },
  { feature: 'Saved applications', values: { free: 'To be defined', pro: 'To be defined', team: 'To be defined' } },
  { feature: 'Testing reports', values: { free: true, pro: true, team: true } },
  { feature: 'Team collaboration', values: { free: false, pro: false, team: 'Planned' } },
  { feature: 'Exportable reports (multiple formats)', values: { free: false, pro: 'Planned', team: 'Planned' } },
  { feature: 'CI/CD integration', values: { free: false, pro: false, team: 'Planned' } },
];
