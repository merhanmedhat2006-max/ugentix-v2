import { AGENT_PROFILES, type AgentProfile, type AgentType } from './agents';

/**
 * Planned details for each agent. All text comes from README.md ("Planned AI Agents").
 * The agents are NOT implemented yet. Nothing here describes working behavior.
 */
export interface AgentDetails extends AgentProfile {
  /** URL slug used by /agents/:id. */
  slug: string;
  capabilities: string[];
  responsibilities: string[];
  interaction_areas: string[];
}

const DETAILS: Record<AgentType, Omit<AgentDetails, keyof AgentProfile>> = {
  ExplorerAgent: {
    slug: 'explorer',
    capabilities: ['Page exploration', 'Navigation paths', 'Feature discovery'],
    responsibilities: [
      'Explore website pages and available features.',
      'Examine navigation paths and interactions.',
      'Help discover different areas of the target application.',
    ],
    interaction_areas: ['Pages and features', 'Navigation paths', 'Interactions'],
  },
  GoalOrientedAgent: {
    slug: 'goal-oriented',
    capabilities: ['Goal attempts', 'Configured workflows', 'Success and failure records'],
    responsibilities: [
      'Attempt to complete predefined user goals.',
      'Follow configured workflows.',
      'Record successful and unsuccessful task completion.',
    ],
    interaction_areas: ['Testing goals', 'Configured workflows', 'Task completion'],
  },
  FrustratedAgent: {
    slug: 'frustrated',
    capabilities: ['Low friction tolerance', 'Confusing interactions', 'Repeated failures'],
    responsibilities: [
      'Simulate users with low tolerance for friction.',
      'Identify confusing interactions and repeated failures.',
      'Help detect situations that may lead to user frustration or abandonment.',
    ],
    interaction_areas: ['Confusing interactions', 'Repeated failures', 'Possible abandonment points'],
  },
  AccessibilityAgent: {
    slug: 'accessibility',
    capabilities: ['Accessibility-related interactions', 'Keyboard navigation', 'Labels and accessible names'],
    responsibilities: [
      'Evaluate accessibility-related interactions.',
      'Examine keyboard navigation.',
      'Check labels, accessible names, and related interaction elements.',
    ],
    interaction_areas: ['Keyboard navigation', 'Labels', 'Accessible names'],
  },
};

export const AGENT_DETAILS: AgentDetails[] = (Object.keys(DETAILS) as AgentType[]).map((t) => ({ ...AGENT_PROFILES[t], ...DETAILS[t] }));

export const getAgentBySlug = (slug: string | undefined) => AGENT_DETAILS.find((a) => a.slug === slug);
export const getAgentByType = (type: AgentType) => AGENT_DETAILS.find((a) => a.agent_type === type) as AgentDetails;

/** Placeholder agent_id used by the mock data and the test wizard (the backend would assign real ids). */
export const agentIdFor = (type: AgentType) => `agent_${getAgentByType(type).slug.replace(/-/g, '_')}`;
export const getAgentById = (agentId: string) => AGENT_DETAILS.find((a) => agentIdFor(a.agent_type) === agentId);
