import type { SimulationDetails } from '../../types/simulation';

/**
 * PROPOSED: the analytics page needs the recorded simulations. All numbers on the page are computed from
 * these records in the browser. No number is stored or made up. A backend could later return the same
 * records, or ready-made aggregates, once its shape is defined.
 */
export interface AnalyticsService {
  readonly mode: 'mock' | 'real';
  listSimulationRecords(): Promise<SimulationDetails[]>;
}
