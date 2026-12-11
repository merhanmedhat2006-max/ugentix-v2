import { Badge, Button, Card } from '../../components/ui';
import { Icon } from '../../icons';
import { WHY_POINTS } from '../../config/landing';
import './home.css';

export function WhySection() {
  return (
    <section className="section" id="why" aria-labelledby="why-title">
      <div className="container why">
        <div className="why__intro">
          <Badge tone="info">Why UGENTIX?</Badge>
          <h2 id="why-title" style={{ marginTop: 'var(--space-3)' }}>Testing that sees your product like users do</h2>
          <p>Traditional testing checks what you already expect. UGENTIX helps you find what you did not.</p>
          <Button to="/signup">Get Started</Button>
        </div>
        <div className="why__list">
          {WHY_POINTS.map((p) => (
            <Card key={p.title} className="why__item" padding="none">
              <Icon name="success" size={22} />
              <div><h3>{p.title}</h3><p>{p.description}</p></div>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
