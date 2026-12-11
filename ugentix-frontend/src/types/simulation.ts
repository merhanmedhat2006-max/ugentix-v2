import type { AgentType } from '../config/agents';
import type { DetectedIssue, SimulationStatus } from './application';
import type { AgentConfiguration } from './test';

/**
 * Draft structures from INTERFACES.md: Agent Action (2.3), Journey Step (2.4), Performance Metric (2.6),
 * Agent Feedback (2.7). Values marked "tentative" there (action types, results, step status, metric names,
 * feedback types) are tentative here too. Extra fields are marked PROPOSED.
 */
export interface AgentAction {
  action_id: string;
  agent_id: string;
  action_type: string;
  page_url: string;
  /** ISO 8601. */
  timestamp: string;
  action_result: 'success' | 'failure';
  error_info?: { error_code: string; message: string };
}

export interface JourneyStep {
  step_id: string;
  journey_id: string;
  agent_id: string;
  action: string;
  /** What kind of action this was (navigation, click, type...), so the step can be named in either language. */
  action_kind?: string;
  page_url: string;
  timestamp: string;
  status: 'completed' | 'failed';
}

export interface PerformanceMetric {
  metric_id: string;
  metric_name: string;
  metric_value: number;
  unit: string;
  timestamp: string;
}

export interface AgentFeedback {
  feedback_id: string;
  agent_id: string;
  feedback_type: string;
  feedback_description: string;
}

/** PROPOSED: feedback as shown in the chat. Only the four fields above come from INTERFACES.md. */
export interface AgentFeedbackMessage extends AgentFeedback {
  timestamp?: string;
  related_issue_ids?: string[];
  recommendation?: string;
  /** True for placeholder messages shown only while no backend data exists. */
  is_demo: boolean;
}

/** PROPOSED run state of one agent inside a simulation. */
export type AgentRunStatus = 'waiting' | 'active' | 'finished' | 'stopped';

export interface SimulationListItem {
  simulation_id: string;
  test_id: string;
  application_id: string;
  application_name: string;
  target_url: string;
  simulation_status: SimulationStatus;
  started_at: string;
  selected_agents: AgentType[];
  issue_count: number;
}

export interface SimulationDetails extends SimulationListItem {
  ended_at: string | null;
  test_configuration: { test_id: string; target_url: string; selected_agents: AgentConfiguration[]; testing_goals: string[]; simulation_settings: Record<string, unknown> };
  agent_run_status: Record<string, AgentRunStatus>;
  actions: AgentAction[];
  journey_steps: JourneyStep[];
  issues: DetectedIssue[];
  /** Distinct findings these issue rows make up: the same unit the report and the fix plan count. */
  finding_count?: number;
  performance_metrics: PerformanceMetric[];
  agent_feedback: AgentFeedbackMessage[];
}

export interface LiveAgentState {
  agent_id: string;
  agent_type: AgentType;
  status: AgentRunStatus;
  current_action: string | null;
  current_page_url: string | null;
  step_count: number;
}

export interface LiveSnapshot {
  simulation_id: string;
  application_name: string;
  simulation_status: SimulationStatus;
  agents: LiveAgentState[];
  journey: JourneyStep[];
  step_count: number;
  /** null when the source cannot report it. */
  issue_count: number | null;
  updated_at: string;
}

export interface LiveCapabilities {
  /** True only when a backend pushes real updates. */
  live_updates: boolean;
  /** True only when the backend supports stopping a simulation. */
  stop_simulation: boolean;
}
