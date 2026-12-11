import type { IconName } from '../icons';
import type { AccordionItem } from '../components/ui';

export interface ResourceItem {
  id: string;
  title: string;
  description: string;
  icon: IconName;
  /** Destination for available resources. Omit for unavailable ones. */
  to?: string;
  status: 'available' | 'coming-soon';
  /** For unavailable items: what exists today. */
  note?: string;
}

/** Only real destinations are linked. Blog and Community do not exist yet and are labelled as such. */
export const RESOURCES: ResourceItem[] = [
  { id: 'documentation', title: 'Documentation', icon: 'resources', to: '/docs', status: 'available', description: 'Project overview, concepts and how UGENTIX works.' },
  { id: 'getting-started', title: 'Getting Started Guide', icon: 'rocket', to: '/docs#getting-started', status: 'available', description: 'The steps from submitting a URL to reading a report.' },
  { id: 'blog', title: 'Blog', icon: 'blog', status: 'coming-soon', description: 'Articles and updates are planned. None have been published yet.' },
  { id: 'faq', title: 'FAQ', icon: 'help', to: '/resources#faq', status: 'available', description: 'Short answers to common questions about the project and its current status.' },
  { id: 'community', title: 'Community', icon: 'community', status: 'coming-soon', description: 'A place to connect with other users is planned. No community channels exist yet.' },
];

/** Answers are based on the project README. */
export const FAQ_ITEMS: AccordionItem[] = [
  { id: 'what', question: 'What is UGENTIX?', answer: 'UGENTIX is an AI-powered software testing platform. AI virtual users interact with a web application, and the platform reports potential usability and functional issues, accessibility-related findings and performance measurements.' },
  { id: 'available', question: 'Can I use UGENTIX today?', answer: 'Yes. Sign up, add the URL of a web application you may test, configure a test and the AI agents browse it in a real browser and return a report.' },
  { id: 'agents', question: 'Which AI agents are planned?', answer: 'Four: ExplorerAgent, GoalOrientedAgent, FrustratedAgent and AccessibilityAgent. Each one represents a distinct user behavior, and each step is decided by an LLM when a model key is configured.' },
  { id: 'report', question: 'What will a testing report contain?', answer: 'A report includes the simulation status, detected issues with severity, performance metrics, agent feedback and recommendations, plus an AI-written executive summary when a model key is configured.' },
  { id: 'pricing', question: 'How much will UGENTIX cost?', answer: 'Pricing has not been decided. The Pricing page shows placeholder values for a Free, a Pro and a Team plan, and they can change.' },
  { id: 'stack', question: 'What technology is proposed?', answer: 'The proposed stack is React and Vite for the frontend, FastAPI and Python for the backend and AI engine, Playwright for browser automation and PostgreSQL for the database. These are proposals, not confirmed choices.' },
];
