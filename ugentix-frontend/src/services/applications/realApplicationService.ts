import { api } from '../http';
import { call } from '../errors';
import type {
  Application, ApplicationDraft, ApplicationStats, DashboardSummary, DetectedIssue, SimulationSummary,
} from '../../types/application';
import type { ApplicationService } from './applicationService';

const enc = encodeURIComponent;

export const realApplicationService: ApplicationService = {
  mode: 'real',
  getDashboardSummary: () => call(() => api<DashboardSummary>('/dashboard')),
  listApplications: () => call(() => api<Application[]>('/applications')),
  getApplication: (id) => call(() => api<Application>(`/applications/${enc(id)}`)),
  createApplication: (draft: ApplicationDraft) => call(() => api<Application>('/applications', { method: 'POST', body: draft })),
  updateApplication: (id, draft) => call(() => api<Application>(`/applications/${enc(id)}`, { method: 'PUT', body: draft })),
  deleteApplication: (id) => call(() => api<void>(`/applications/${enc(id)}`, { method: 'DELETE' })),
  listSimulations: (id) => call(() => api<SimulationSummary[]>(`/applications/${enc(id)}/simulations`)),
  listIssues: (id) => call(() => api<DetectedIssue[]>(`/applications/${enc(id)}/issues`)),
  getApplicationStats: (id) => call(() => api<ApplicationStats>(`/applications/${enc(id)}/stats`)),
};
