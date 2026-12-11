import type {
  Application, ApplicationDraft, ApplicationStats, DashboardSummary, DetectedIssue, SimulationSummary,
} from '../../types/application';

/**
 * Contract for application data. The mock implementation serves demo data in the browser.
 * The real implementation is a stub until a backend exists. The UI only talks to this interface.
 * No method ever contacts the target URL: scanning is never done from the frontend.
 */
export interface ApplicationService {
  readonly mode: 'mock' | 'real';
  getDashboardSummary(): Promise<DashboardSummary>;
  listApplications(): Promise<Application[]>;
  getApplication(application_id: string): Promise<Application>;
  createApplication(draft: ApplicationDraft): Promise<Application>;
  updateApplication(application_id: string, draft: ApplicationDraft): Promise<Application>;
  deleteApplication(application_id: string): Promise<void>;
  listSimulations(application_id: string): Promise<SimulationSummary[]>;
  listIssues(application_id: string): Promise<DetectedIssue[]>;
  getApplicationStats(application_id: string): Promise<ApplicationStats>;
}
