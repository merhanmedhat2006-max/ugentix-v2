import explorerImg from '../assets/agents/explorer.png';
import goalOrientedImg from '../assets/agents/goal-oriented.png';
import frustratedImg from '../assets/agents/frustrated.png';
import accessibilityImg from '../assets/agents/accessibility.png';

/** agent_type values as defined in INTERFACES.md (Agent Configuration). */
export type AgentType = 'ExplorerAgent' | 'GoalOrientedAgent' | 'FrustratedAgent' | 'AccessibilityAgent';

export interface AgentProfile {
  agent_type: AgentType;
  name: string;
  role: string;
  /** Short description taken from the README (planned behavior). */
  description: string;
  image: string;
  color: string;
}

/** Static identity of the four planned agents. This is not result data. */
export const AGENT_PROFILES: Record<AgentType, AgentProfile> = {
  ExplorerAgent: {
    agent_type: 'ExplorerAgent',
    name: 'Explorer Agent',
    role: 'Website exploration',
    description: 'Explores website pages and available features, and examines navigation paths and interactions.',
    image: explorerImg,
    color: 'var(--color-agent-explorer)',
  },
  GoalOrientedAgent: {
    agent_type: 'GoalOrientedAgent',
    name: 'Goal-Oriented Agent',
    role: 'Goal completion',
    description: 'Attempts predefined user goals, follows configured workflows, and records successful and unsuccessful tasks.',
    image: goalOrientedImg,
    color: 'var(--color-agent-goal-oriented)',
  },
  FrustratedAgent: {
    agent_type: 'FrustratedAgent',
    name: 'Frustrated Agent',
    role: 'Friction detection',
    description: 'Simulates low tolerance for friction and helps detect confusing interactions and repeated failures.',
    image: frustratedImg,
    color: 'var(--color-agent-frustrated)',
  },
  AccessibilityAgent: {
    agent_type: 'AccessibilityAgent',
    name: 'Accessibility Agent',
    role: 'Accessibility evaluation',
    description: 'Evaluates accessibility-related interactions, keyboard navigation, labels and accessible names.',
    image: accessibilityImg,
    color: 'var(--color-agent-accessibility)',
  },
};

export const AGENT_LIST: AgentProfile[] = Object.values(AGENT_PROFILES);
