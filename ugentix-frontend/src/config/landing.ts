import type { IconName } from '../icons';
import type { AgentType } from './agents';

/** Landing page copy. Based on README.md (planned features, no invented capabilities). */

export const HOW_IT_WORKS_STEPS: { title: string; description: string; icon: IconName }[] = [
  { title: 'Add Website', description: 'Submit the URL of the web application you want to test.', icon: 'globe' },
  { title: 'Choose Agents', description: 'Pick the AI virtual users that should explore your application.', icon: 'agents' },
  { title: 'Run Simulation', description: 'The agents interact with your application and their journeys are recorded.', icon: 'simulation' },
  { title: 'Get Insights', description: 'Review detected issues, feedback and recommendations in a structured report.', icon: 'lightbulb' },
];

export const AGENT_HIGHLIGHTS: Record<AgentType, string[]> = {
  ExplorerAgent: ['Website exploration', 'Navigation discovery', 'Examining website interactions'],
  GoalOrientedAgent: ['Completing predefined goals', 'Following configured workflows', 'Recording successful and unsuccessful tasks'],
  FrustratedAgent: ['Simulating low tolerance for friction', 'Identifying confusing interactions', 'Detecting repeated failures'],
  AccessibilityAgent: ['Evaluating accessibility-related interactions', 'Examining keyboard navigation', 'Checking labels and accessible names'],
};

export const PLATFORM_FEATURES: { title: string; description: string; icon: IconName }[] = [
  { title: 'Application Submission', description: 'Submit the URL of the target web application.', icon: 'globe' },
  { title: 'Test Configuration', description: 'Configure simulation settings, scenarios and user behavior parameters.', icon: 'sliders' },
  { title: 'Website Exploration', description: 'Explore pages, navigation and available features.', icon: 'howItWorks' },
  { title: 'Goal-Oriented Testing', description: 'Execute predefined user goals and workflows.', icon: 'target' },
  { title: 'User Journey Tracking', description: 'Record user actions, navigation steps and interaction outcomes.', icon: 'route' },
  { title: 'Issue Detection', description: 'Identify potential usability and functional issues.', icon: 'bug' },
  { title: 'Performance Monitoring', description: 'Collect basic performance measurements during simulations.', icon: 'gauge' },
  { title: 'AI-Generated Feedback', description: 'Receive feedback from each agent, based on simulated interactions.', icon: 'message' },
  { title: 'Testing Reports', description: 'Get structured reports with results, issues and recommendations.', icon: 'report' },
];

export const WHY_POINTS: { title: string; description: string }[] = [
  { title: 'Beyond predefined test cases', description: 'Virtual users with different behaviors, not only scripted checks.' },
  { title: 'Different perspectives', description: 'See the same application through four distinct user behaviors.' },
  { title: 'Find hidden usability problems', description: 'Surface confusing navigation that conventional testing can miss.' },
  { title: 'Save manual testing time', description: 'Cover more scenarios than manual testing alone usually can.' },
  { title: 'Actionable insights', description: 'Structured findings and recommendations your team can act on.' },
];

export const FOOTER_LINKS: { heading: string; links: { label: string; to: string }[] }[] = [
  { heading: 'Product', links: [{ label: 'Product', to: '/product' }, { label: 'Use Cases', to: '/use-cases' }, { label: 'Pricing', to: '/pricing' }] },
  { heading: 'Company', links: [{ label: 'Resources', to: '/resources' }, { label: 'Docs', to: '/docs' }, { label: 'Get Started', to: '/signup' }] },
];
