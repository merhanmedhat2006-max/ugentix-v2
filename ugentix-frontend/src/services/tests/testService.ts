import type { TestSubmissionRequest, TestSubmissionResult } from '../../types/test';

/** Submission contract. No simulation is started from the frontend. */
export interface QuickTestRequest {
  application_name: string;
  target_url: string;
  /** Optional caps from the collapsed "Options" block; the engine's defaults apply when they are absent. */
  max_pages?: number;
  time_budget_minutes?: number;
}

/** The short form's answer: the run that was started, and the page that shows it. */
export interface QuickTestResult {
  submission_status: string;
  test_id: string;
  simulation_id: string;
  application_id: string;
  simulation_started: boolean;
  message: string;
}

export interface TestService {
  readonly mode: 'mock' | 'real';
  submitTestConfiguration(request: TestSubmissionRequest): Promise<TestSubmissionResult>;
  /** Start a run from a name and a URL: the backend decides the visitors, the goals and every setting. */
  submitQuickTest(request: QuickTestRequest): Promise<QuickTestResult>;
}
