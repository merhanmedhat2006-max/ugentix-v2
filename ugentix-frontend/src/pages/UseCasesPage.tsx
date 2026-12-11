import { PageHero } from '../components/sections/PageHero';
import { AgentChips } from '../components/sections/AgentChips';
import { Button, Card } from '../components/ui';
import { Icon } from '../icons';
import { USE_CASES } from '../config/product';
import { CtaSection } from './home/CtaSection';
import './home/home.css';
import './public.css';

export function UseCasesPage() {
  return (
    <>
      <PageHero
        badge="Use Cases"
        title="Made for the people who build and run web apps"
        description="See how UGENTIX's planned capabilities can help different roles. Everything described here is planned, not yet available."
        actions={<Button to="/product" size="lg" variant="secondary">Explore Product</Button>}
      >
        <nav className="chip-nav" aria-label="Use cases">
          {USE_CASES.map((u) => <a key={u.id} href={`#${u.id}`}>{u.title}</a>)}
        </nav>
      </PageHero>

      <section className="section">
        <div className="container usecase-list">
          {USE_CASES.map((u) => (
            <Card key={u.id} padding="lg" className="usecase anchor-target" id={u.id}>
              <div>
                <div className="usecase__head">
                  <span className="icon-chip"><Icon name={u.icon} size={26} /></span>
                  <h2>{u.title}</h2>
                </div>
                <p style={{ marginTop: 'var(--space-3)' }}>{u.summary}</p>
              </div>
              <div>
                <h3>How UGENTIX can help</h3>
                <ul className="usecase__benefits">
                  {u.benefits.map((b) => <li key={b}><Icon name="check" size={16} />{b}</li>)}
                </ul>
              </div>
              <div className="usecase__agents">
                <h3>Agents that can help</h3>
                <AgentChips agents={u.agents} />
              </div>
            </Card>
          ))}
        </div>
      </section>

      <CtaSection />
    </>
  );
}
