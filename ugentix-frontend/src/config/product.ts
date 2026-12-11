import type { IconName } from '../icons';
import type { AgentType } from './agents';

/** Product and use-case copy. Based on README.md. */

export interface Capability {
  id: string;
  title: string;
  description: string;
  icon: IconName;
  agent?: AgentType;
}

export const CAPABILITIES: Capability[] = [
  { id: 'simulation', title: 'AI Virtual User Simulation', icon: 'bot', description: 'Specialized AI agents simulate different types of user behavior while interacting with your web application, instead of relying only on predefined test cases.' },
  { id: 'exploration', title: 'Website Exploration', icon: 'howItWorks', agent: 'ExplorerAgent', description: 'Explore website pages, navigation paths and available features to discover different areas of the application.' },
  { id: 'goals', title: 'Goal-Oriented Testing', icon: 'target', agent: 'GoalOrientedAgent', description: 'Attempt predefined user goals and configured workflows, and record which tasks succeed and which fail.' },
  { id: 'journeys', title: 'User Journey Tracking', icon: 'route', description: 'Record user actions, navigation steps and interaction outcomes so a journey can be reviewed step by step.' },
  { id: 'issues', title: 'Issue Detection', icon: 'bug', agent: 'FrustratedAgent', description: 'Identify potential usability and functional issues, including confusing interactions and repeated failures that could lead to frustration.' },
  { id: 'accessibility', title: 'Accessibility-Related Evaluation', icon: 'accessibility', agent: 'AccessibilityAgent', description: 'Examine accessibility-related interactions such as keyboard navigation, labels and accessible names.' },
  { id: 'performance', title: 'Performance Monitoring', icon: 'gauge', description: 'Collect basic performance measurements during simulations.' },
  { id: 'feedback', title: 'AI-Generated Feedback', icon: 'message', description: 'Receive feedback from each agent, based on its simulated interactions, with related issues and recommendations.' },
  { id: 'reports', title: 'Testing Reports', icon: 'report', description: 'Generate structured reports with simulation results, detected issues and recommendations.' },
];

export const WORKFLOW_STEPS: { title: string; description: string; icon: IconName }[] = [
  { title: 'Submit your application', description: 'Provide the URL of the web application you want to test.', icon: 'globe' },
  { title: 'Configure the test', description: 'Choose the agents and set simulation settings, scenarios and behavior parameters.', icon: 'sliders' },
  { title: 'Agents interact', description: 'Each agent explores the application and works through its goals in its own way.', icon: 'simulation' },
  { title: 'Journeys and issues are recorded', description: 'Actions, navigation steps, outcomes, potential issues and performance measurements are collected.', icon: 'route' },
  { title: 'Review feedback and the report', description: 'Read agent feedback, detected issues and recommendations in a structured report.', icon: 'report' },
];

export const FUTURE_ENHANCEMENTS: string[] = [
  'Advanced LLM-powered agent decision-making',
  'Customizable AI user personas',
  'More advanced accessibility evaluation',
  'Advanced performance and load testing',
  'Real-time simulation monitoring',
  'Interactive dashboards and visual analytics',
  'Historical testing comparisons',
  'Automated regression testing',
  'Exportable reports in multiple formats',
  'Integration with CI/CD pipelines',
  'Support for additional agent types and testing scenarios',
];

export interface UseCase {
  id: string;
  title: string;
  icon: IconName;
  summary: string;
  benefits: string[];
  agents: AgentType[];
}

export const USE_CASES: UseCase[] = [
  {
    id: 'developers', title: 'Software Developers', icon: 'code',
    summary: 'Check how your application behaves for different users before you ship it.',
    benefits: [
      'Website exploration can show which pages and features are reachable through navigation.',
      'User journey tracking can show where an interaction ended or went wrong.',
      'Issue detection and basic performance measurements can point to problems worth fixing.',
    ],
    agents: ['ExplorerAgent', 'GoalOrientedAgent'],
  },
  {
    id: 'qa', title: 'QA Engineers', icon: 'qa',
    summary: 'Add diverse user behavior on top of your predefined test cases.',
    benefits: [
      'Goal-oriented testing can follow configured workflows and record successful and unsuccessful tasks.',
      'Frustration-focused simulation can help find repeated failures that scripted checks may miss.',
      'Structured reports can collect results, issues and recommendations in one place.',
    ],
    agents: ['GoalOrientedAgent', 'FrustratedAgent'],
  },
  {
    id: 'designers', title: 'UI/UX Designers', icon: 'design',
    summary: 'Find confusing navigation and friction in the experience you designed.',
    benefits: [
      'Agent feedback can describe confusing interactions from a user point of view.',
      'The FrustratedAgent is designed to help detect situations that may lead to frustration or abandonment.',
      'Accessibility-related checks can look at labels, accessible names and keyboard navigation.',
    ],
    agents: ['FrustratedAgent', 'AccessibilityAgent', 'ExplorerAgent'],
  },
  {
    id: 'product-teams', title: 'Product Teams', icon: 'product',
    summary: 'Understand how different kinds of users may experience your product.',
    benefits: [
      'Compare how the same application is experienced from four distinct user behaviors.',
      'See whether users can complete the goals your product is built around.',
      'Use recommendations in testing reports to help decide what to improve next.',
    ],
    agents: ['GoalOrientedAgent', 'ExplorerAgent', 'FrustratedAgent'],
  },
  {
    id: 'startups', title: 'Startups', icon: 'rocket',
    summary: 'Get broader coverage before launch when manual testing time is limited.',
    benefits: [
      'Simulated users can cover more scenarios than manual testing alone usually can.',
      'One submitted URL and a short configuration start a test.',
      'Reports turn the results into findings a small team can act on.',
    ],
    agents: ['ExplorerAgent', 'GoalOrientedAgent', 'FrustratedAgent', 'AccessibilityAgent'],
  },
  {
    id: 'owners', title: 'Web Application Owners', icon: 'building',
    summary: 'See how your live or soon-to-launch application holds up for real users.',
    benefits: [
      'Submit the URL of your application and review what the agents found.',
      'Issue detection, performance measurements and accessibility-related checks appear together in a report.',
      'Recommendations help you decide where to start.',
    ],
    agents: ['ExplorerAgent', 'AccessibilityAgent', 'GoalOrientedAgent'],
  },
];
