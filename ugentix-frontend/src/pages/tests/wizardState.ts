import { AGENT_DETAILS } from '../../config/agentDetails';
import type { AgentType } from '../../config/agents';
import { MAX_GOAL_LENGTH } from '../../config/testConfig';
import type { Application } from '../../types/application';
import type { TestSubmissionRequest } from '../../types/test';

export interface WizardState {
  application_id: string | null;
  testing_goals: string[];
  selected_types: AgentType[];
  /** Kept per agent type, even if the agent is deselected and selected again. */
  agent_enabled: Record<AgentType, boolean>;
  agent_settings: Record<AgentType, Record<string, unknown>>;
  simulation_settings: Record<string, unknown>;
}

export function initialState(applicationId: string | null, slugs: string[]): WizardState {
  const types = AGENT_DETAILS.filter((a) => slugs.includes(a.slug)).map((a) => a.agent_type);
  return {
    application_id: applicationId,
    testing_goals: [],
    selected_types: types,
    agent_enabled: { ExplorerAgent: true, GoalOrientedAgent: true, FrustratedAgent: true, AccessibilityAgent: true },
    agent_settings: { ExplorerAgent: {}, GoalOrientedAgent: {}, FrustratedAgent: {}, AccessibilityAgent: {} },
    simulation_settings: {},
  };
}

/** Returns an error message when the step cannot be left yet. */
export function validateStep(stepId: string, s: WizardState): string | undefined {
  switch (stepId) {
    case 'application':
      return s.application_id ? undefined : 'Select an application to test.';
    case 'goals':
      return s.testing_goals.length > 0 ? undefined : 'Add at least one testing goal.';
    case 'agents':
      return s.selected_types.length > 0 ? undefined : 'Select at least one AI agent.';
    case 'agent_settings':
      return s.selected_types.some((t) => s.agent_enabled[t]) ? undefined : 'Keep at least one selected agent enabled.';
    default:
      return undefined;
  }
}

export function validateGoal(text: string, existing: string[]): string | undefined {
  const v = text.trim();
  if (!v) return 'Write a goal before adding it.';
  if (v.length > MAX_GOAL_LENGTH) return `A goal must be ${MAX_GOAL_LENGTH} characters or fewer.`;
  if (existing.some((g) => g.toLowerCase() === v.toLowerCase())) return 'This goal is already in the list.';
  return undefined;
}

/** Builds the draft Test Configuration (INTERFACES.md 2.1) with Agent Configurations (2.2). */
export function buildRequest(s: WizardState, app: Application): TestSubmissionRequest {
  return {
    application_id: app.application_id,
    test_configuration: {
      target_url: app.target_url,
      selected_agents: s.selected_types.map((type) => ({
        agent_id: `agent_${(AGENT_DETAILS.find((a) => a.agent_type === type)?.slug ?? type).replace(/-/g, '_')}`,
        agent_type: type,
        agent_settings: s.agent_settings[type],
        enabled: s.agent_enabled[type],
      })),
      testing_goals: s.testing_goals,
      simulation_settings: s.simulation_settings,
    },
  };
}
