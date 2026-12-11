import { api } from '../http';
import { call } from '../errors';
import type { SimulationDetails } from '../../types/simulation';
import type { AnalyticsService } from './analyticsService';

export const realAnalyticsService: AnalyticsService = {
  mode: 'real',
  listSimulationRecords: () => call(() => api<SimulationDetails[]>('/analytics/simulations')),
};
