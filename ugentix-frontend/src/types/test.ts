import type { AgentType } from '../config/agents';

/** Draft structures from INTERFACES.md sections 2.1 and 2.2. */
export interface AgentConfiguration {
  agent_id: string;
  agent_type: AgentType;
  agent_settings: Record<string, unknown>;
  /** INTERFACES.md notes this field may be renamed to is_enabled. */
  enabled: boolean;
}

export interface TestConfiguration {
  test_id: string;
  target_url: string;
  selected_agents: AgentConfiguration[];
  testing_goals: string[];
  simulation_settings: Record<string, unknown>;
}

/** PROPOSED: what the frontend submits. test_id is assigned by the backend, so it is not sent. */
export interface TestSubmissionRequest {
  application_id: string;
  test_configuration: Omit<TestConfiguration, 'test_id'>;
}

/** PROPOSED response. A simulation counts as started only when the backend says so. */
export interface TestSubmissionResult {
  submission_status: 'accepted' | 'mock_not_sent';
  test_id: string;
  simulation_started: boolean;
  message: string;
}
