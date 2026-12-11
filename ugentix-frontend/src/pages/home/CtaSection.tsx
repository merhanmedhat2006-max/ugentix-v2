import { Button } from '../../components/ui';
import { AGENT_LIST } from '../../config/agents';
import './home.css';

export function CtaSection() {
  return (
    <section className="section" style={{ paddingTop: 0 }} aria-labelledby="cta-title">
      <div className="container">
        <div className="cta">
          <div className="cta__faces" aria-hidden="true">
            {AGENT_LIST.map((a) => (
              <div key={a.agent_type} className="cta__face" style={{ background: a.color }}><img src={a.image} alt="" /></div>
            ))}
          </div>
          <h2 id="cta-title">Test Smarter, Ship Stronger.</h2>
          <p>Let AI virtual users test your website before launch.</p>
          <div className="cta__actions">
            <Button to="/signup" size="lg">Get Started</Button>
            <Button to="/product" size="lg" variant="secondary">Explore Product</Button>
          </div>
        </div>
      </div>
    </section>
  );
}
