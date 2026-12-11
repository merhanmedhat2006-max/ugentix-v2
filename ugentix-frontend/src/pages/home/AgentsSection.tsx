import { Badge, Button, Card } from '../../components/ui';
import { AGENT_LIST } from '../../config/agents';
import { AGENT_HIGHLIGHTS } from '../../config/landing';
import './home.css';

export function AgentsSection() {
  return (
    <section className="section" id="agents" aria-labelledby="agents-title">
      <div className="container">
        <div className="section__head">
          <Badge tone="info">The team</Badge>
          <h2 id="agents-title" style={{ marginTop: 'var(--space-3)' }}>Meet Your AI Agents</h2>
          <p>Four specialized virtual users, each looking at your application in a different way.</p>
        </div>
        <div className="agent-grid">
          {AGENT_LIST.map((agent) => (
            <Card key={agent.agent_type} padding="none" className="agent-card">
              <div className="agent-card__media" style={{ background: agent.color }}>
                <img src={agent.image} alt={`${agent.name} character`} loading="lazy" />
              </div>
              <div className="agent-card__body">
                <div><Badge color={agent.color}>{agent.role}</Badge></div>
                <h3>{agent.name}</h3>
                <ul className="agent-card__list">
                  {AGENT_HIGHLIGHTS[agent.agent_type].map((h) => <li key={h}>{h}</li>)}
                </ul>
              </div>
            </Card>
          ))}
        </div>
        <div style={{ textAlign: 'center', marginTop: 'var(--space-6)' }}>
          <Button to="/product" variant="secondary" icon="arrowRight">Explore Product</Button>
        </div>
      </div>
    </section>
  );
}
