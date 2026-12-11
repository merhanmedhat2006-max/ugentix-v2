/**
 * Documentation content. Based on README.md and INTERFACES.md (both drafts).
 * UGENTIX is in the planning and design phase: everything documented here is planned.
 */
export type DocBlock =
  | { type: 'p'; text: string }
  | { type: 'ul'; items: string[] }
  | { type: 'code'; text: string }
  | { type: 'note'; tone: 'planned' | 'info'; text: string }
  | { type: 'table'; head: string[]; rows: string[][] };

export interface DocSection {
  id: string;
  title: string;
  status?: 'planned' | 'coming-soon';
  blocks: DocBlock[];
}

const PLANNED_NOTE: DocBlock = { type: 'note', tone: 'info', text: 'Available now in the app: sign up, add an application and run a test to see this in action.' };

export const DOC_SECTIONS: DocSection[] = [
  {
    id: 'introduction', title: 'Introduction',
    blocks: [
      { type: 'p', text: 'UGENTIX is an AI-powered software testing platform. AI virtual users interact with a web application to evaluate user journeys, find potential usability and functional issues, assess accessibility-related interactions and monitor performance.' },
      { type: 'p', text: 'Instead of relying only on predefined test cases, UGENTIX models different user behaviors to show how real users may experience an application.' },
      { type: 'note', tone: 'info', text: 'These docs describe how UGENTIX works. The AI engine is LLM-driven when a Gemini key is configured, and rule-based otherwise.' },
    ],
  },
  {
    id: 'project-overview', title: 'Project Overview',
    blocks: [
      { type: 'p', text: 'UGENTIX addresses these problems: predefined test cases may not represent real user behavior, usability problems can stay hidden, and manual testing is slow and may not cover enough scenarios.' },
      { type: 'p', text: 'The solution is a set of specialized AI agents that run different user journeys and return structured feedback. The architecture has these components:' },
      { type: 'table', head: ['Component', 'Role'], rows: [
        ['Frontend', 'Submit URLs and configurations, start and monitor simulations, display results and reports.'],
        ['Backend', 'Validate requests, manage configurations, coordinate simulations.'],
        ['AI Engine', 'Initialize agents, coordinate execution, process results.'],
        ['Browser Automation', 'Manage browser sessions and execute interactions for the agents.'],
        ['Journey Tracker and Analyzer', 'Record agent actions and analyze journeys.'],
        ['Issue Detector', 'Identify potential problems in recorded journeys.'],
        ['Performance Monitor', 'Collect performance measurements during a simulation.'],
        ['Report Generator', 'Combine results into a structured report.'],
      ] },
      { type: 'p', text: 'Proposed technologies (not confirmed): React and Vite for the frontend, FastAPI and Python for the backend and AI engine, Playwright for browser automation, PostgreSQL for storage and Pytest for testing.' },
    ],
  },
  {
    id: 'getting-started', title: 'Getting Started', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'The flow has five steps:' },
      { type: 'ul', items: [
        'Submit the URL of your web application.',
        'Choose the AI agents and configure the test.',
        'Start the simulation.',
        'Watch the agents work through your application.',
        'Review the feedback, issues and recommendations in the testing report.',
      ] },
    ],
  },
  {
    id: 'adding-an-application', title: 'Adding an Application', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'You add an application by submitting the URL of the web application to test. This becomes the target_url of a test.' },
      { type: 'ul', items: [
        'Use the full address, starting with http:// or https://.',
        'The application URL is required to configure a test.',
      ] },
    ],
  },
  {
    id: 'configuring-a-test', title: 'Configuring a Test', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'A test configuration describes one simulation run. The draft fields are:' },
      { type: 'table', head: ['Field', 'Required', 'Purpose'], rows: [
        ['test_id', 'Yes', 'Unique identifier of the test.'],
        ['target_url', 'Yes', 'URL of the web application to test.'],
        ['selected_agents', 'Yes', 'The agents chosen for the simulation.'],
        ['testing_goals', 'Yes (tentative)', 'User goals or workflows to attempt.'],
        ['simulation_settings', 'No (tentative)', 'Additional parameters such as limits and behavior options.'],
      ] },
      { type: 'code', text: '{\n  "test_id": "test_001",\n  "target_url": "https://example.com",\n  "selected_agents": [\n    { "agent_id": "agent_001", "agent_type": "ExplorerAgent", "agent_settings": {}, "enabled": true }\n  ],\n  "testing_goals": ["Locate the contact page"],\n  "simulation_settings": {}\n}' },
    ],
  },
  {
    id: 'understanding-ai-agents', title: 'Understanding AI Agents', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'Four agents, each representing a distinct user behavior; the agent_type value identifies it.' },
      { type: 'table', head: ['agent_type', 'What it does'], rows: [
        ['ExplorerAgent', 'Explores pages and features and examines navigation paths and interactions.'],
        ['GoalOrientedAgent', 'Attempts predefined goals and configured workflows and records successful and unsuccessful tasks.'],
        ['FrustratedAgent', 'Simulates low tolerance for friction to find confusing interactions and repeated failures.'],
        ['AccessibilityAgent', 'Evaluates keyboard navigation, labels and accessible names.'],
      ] },
      { type: 'p', text: 'Each selected agent has an agent_id, an agent_type, optional agent_settings and an enabled flag.' },
    ],
  },
  {
    id: 'understanding-simulations', title: 'Understanding Simulations', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'During a simulation each agent observes the current state of the website, decides on the next interaction, requests a browser action and records the outcome.' },
      { type: 'ul', items: [
        'Every action is recorded with an agent identifier, action type, page URL, timestamp, result and optional error information.',
        'Recorded actions form user journeys made of journey steps.',
        'Journeys may be analyzed for failed interactions, repeated unsuccessful actions, confusing navigation and incomplete journeys.',
        'Performance measurements may be collected during the run.',
      ] },
    ],
  },
  {
    id: 'understanding-reports', title: 'Understanding Reports', 
    blocks: [
      PLANNED_NOTE,
      { type: 'p', text: 'A testing report combines the results of a simulation. The draft fields are:' },
      { type: 'table', head: ['Field', 'Purpose'], rows: [
        ['report_id', 'Unique identifier of the report.'],
        ['test_id', 'The test the report belongs to.'],
        ['simulation_status', 'Final status of the simulation.'],
        ['detected_issues', 'Issues found during the simulation.'],
        ['performance_metrics', 'Measurements collected.'],
        ['agent_feedback', 'Feedback generated by the agents.'],
        ['generated_at', 'When the report was generated.'],
      ] },
    ],
  },
  {
    id: 'api-documentation', title: 'API Documentation', status: 'coming-soon',
    blocks: [
      { type: 'note', tone: 'info', text: 'There is no public API and no API reference yet; the REST API the frontend uses lives in the backend under /api.' },
      { type: 'p', text: 'The communication between the frontend and backend is still being defined. API documentation will be published after the interfaces are agreed and implemented.' },
      { type: 'p', text: 'The draft data structures that are being discussed are: Test Configuration, Agent Configuration, Agent Action, Journey Step, Detected Issue, Performance Metric, Agent Feedback and Testing Report.' },
    ],
  },
];
