import { Badge } from '../../components/ui';
import { Icon, type IconName } from '../../icons';
import './home.css';

const POINTS: { title: string; text: string; icon: IconName }[] = [
  { title: 'Virtual users', text: 'Specialized AI agents, each representing a distinct user behavior.', icon: 'agents' },
  { title: 'User journeys', text: 'Agents execute different journeys through your web application.', icon: 'route' },
  { title: 'Structured findings', text: 'Potential problems, feedback and recommendations in one report.', icon: 'report' },
];

export function WhatIsSection() {
  return (
    <section className="section section--white" id="what-is" aria-labelledby="what-title">
      <div className="container what">
        <div>
          <Badge tone="info">What is UGENTIX?</Badge>
          <h2 id="what-title" style={{ marginTop: 'var(--space-3)' }}>An AI-powered platform that simulates real users</h2>
          <p>
            UGENTIX is an AI-powered software testing platform that simulates different types of virtual users
            interacting with web applications. It helps teams evaluate user journeys, find potential usability and
            functional issues, assess accessibility-related interactions and monitor performance.
          </p>
          <p>
            Instead of relying only on predefined test cases, UGENTIX models diverse user behaviors to show how real
            people may experience your application.
          </p>
        </div>
        <div className="what__points">
          {POINTS.map((p) => (
            <div key={p.title} className="what__point">
              <span className="icon-chip"><Icon name={p.icon} /></span>
              <div><h3>{p.title}</h3><p>{p.text}</p></div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
