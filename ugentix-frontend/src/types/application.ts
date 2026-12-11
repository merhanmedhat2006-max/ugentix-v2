/**
 * Application, simulation and issue shapes used by Group 5.
 * Field names are snake_case as in INTERFACES.md. INTERFACES.md (draft) has no "Application" schema,
 * so Application, SimulationSummary and ActivityItem are PROPOSED shapes for future backend integration.
 * DetectedIssue follows section 2.5 of INTERFACES.md, plus link fields that are marked as proposed.
 */

/** Tentative values: derived from the simulations of an application. */
export type ApplicationStatus = 'not_tested' | 'testing' | 'tested';
/** Tentative values (INTERFACES.md marks simulation_status values as tentative). */
export type SimulationStatus = 'queued' | 'running' | 'completed' | 'failed';
/** Tentative scale (INTERFACES.md: "scale to be defined"). */
export type IssueSeverity = 'low' | 'medium' | 'high';

export interface Application {
  application_id: string;
  application_name: string;
  target_url: string;
  description: string;
  /** ISO 8601. */
  created_at: string;
  /** ISO 8601, or null when the application was never tested. */
  last_tested_at: string | null;
  simulation_count: number;
  status: ApplicationStatus;
}

/** Fields the user can set. */
export interface ApplicationDraft {
  application_name: string;
  target_url: string;
  description: string;
}

export interface SimulationSummary {
  simulation_id: string;
  application_id: string;
  test_id: string;
  simulation_status: SimulationStatus;
  /** ISO 8601. */
  started_at: string;
  /** Number of agents used (tentative). */
  agent_count: number;
  issue_count: number;
}

export interface DetectedIssue {
  /** Every simulated visitor that hit this, added by the report generator. */
  related_agents?: string[];
  issue_id: string;
  issue_type: string;
  /** The stable defect code and the values its sentence needs, so the screen can say it in either language. */
  code?: string;
  params?: Record<string, unknown>;
  description: string;
  severity: IssueSeverity;
  page_url: string;
  related_agent?: string;
  /** Proposed link fields. */
  application_id: string;
  simulation_id: string;
  /** ISO 8601. */
  detected_at: string;
}

export interface ActivityItem {
  activity_id: string;
  application_id: string;
  message: string;
  /** ISO 8601. */
  timestamp: string;
}

export interface ChartPoint { label: string; value: number }

export interface DashboardSummary {
  total_applications: number;
  total_simulations: number;
  completed_tests: number;
  detected_issues: number;
  simulations_by_status: Record<SimulationStatus, number>;
  simulations_per_week: ChartPoint[];
  issues_by_severity: Record<IssueSeverity, number>;
  recent_activity: ActivityItem[];
}

export interface ApplicationStats {
  total_simulations: number;
  completed_simulations: number;
  failed_simulations: number;
  total_issues: number;
  issues_by_severity: Record<IssueSeverity, number>;
  last_tested_at: string | null;
}

export type ServiceErrorCode = 'not_available' | 'not_found' | 'unknown';

export class ServiceError extends Error {
  code: ServiceErrorCode;
  constructor(code: ServiceErrorCode, message: string) {
    super(message);
    this.name = 'ServiceError';
    this.code = code;
  }
}
