import type { AgentType } from './agents';

/**
 * Configurable parameters.
 * INTERFACES.md (draft) defines `agent_settings` and `simulation_settings` as objects with NO listed fields
 * ("tentative"). So no parameter is defined here. When the contract lists parameters, add them to these
 * arrays and the forms render them. Until then both objects are submitted empty.
 */
export type SettingType = 'boolean' | 'number' | 'text' | 'select';

export interface SettingDefinition {
  key: string;
  label: string;
  type: SettingType;
  description?: string;
  options?: { value: string; label: string }[];
  min?: number;
  max?: number;
}

/** Optional custom persona: the LLM writes each agent's prompt from these two fields. */
const PERSONA_FIELDS: SettingDefinition[] = [
  { key: 'persona_name', label: 'Persona name', type: 'text', description: 'Optional. A virtual-user name for this agent, for example "Budget-conscious shopper".' },
  { key: 'persona_description', label: 'Persona description', type: 'text', description: 'Optional. How this virtual user behaves and what they care about; the AI writes the agent prompt from it.' },
];

export const AGENT_SETTING_DEFINITIONS: Record<AgentType, SettingDefinition[]> = {
  ExplorerAgent: [...PERSONA_FIELDS],
  GoalOrientedAgent: [...PERSONA_FIELDS],
  FrustratedAgent: [
    ...PERSONA_FIELDS,
    { key: 'max_retries', label: 'Clicks before giving up', type: 'number', min: 1, max: 5, description: 'How many times the agent repeats a click that does nothing (default 3).' },
  ],
  AccessibilityAgent: [
    ...PERSONA_FIELDS,
    { key: 'max_tabs', label: 'Tab presses per page', type: 'number', min: 5, max: 60, description: 'How many times the Tab key is pressed on each page (default 25).' },
  ],
};

/** Parameters understood by the AI Engine (ai_engine/engine.py). Empty fields use the engine defaults. */
export const SIMULATION_SETTING_DEFINITIONS: SettingDefinition[] = [
  { key: 'max_pages', label: 'Maximum pages per agent', type: 'number', min: 1, max: 20, description: 'How many pages the agents may visit (default 8).' },
  { key: 'step_delay_ms', label: 'Pause between steps (ms)', type: 'number', min: 0, max: 3000, description: 'Slows the agents down so the live view is easy to follow (default 250).' },
  { key: 'submit_forms', label: 'Allow agents to submit forms', type: 'boolean', description: 'Off by default: agents fill forms with sample data but do not submit them to your site.' },
];

export const WIZARD_STEPS = [
  { id: 'application', title: 'Choose an application' },
  { id: 'goals', title: 'What should users try?' },
  { id: 'agents', title: 'Choose the AI users' },
  { id: 'agent_settings', title: 'Adjust each AI user' },
  { id: 'simulation_settings', title: 'Set the test options' },
  { id: 'review', title: 'Check it over' },
  { id: 'submit', title: 'Start the test' },
] as const;

export const MAX_GOAL_LENGTH = 200;
