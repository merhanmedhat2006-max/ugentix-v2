import { Button } from '../../components/ui';
import { AGENT_LIST } from '../../config/agents';
import './home.css';

export function HeroSection() {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <span className="hero__blob hero__blob--pink" />
      <span className="hero__blob hero__blob--yellow" />
      <span className="hero__blob hero__blob--mint" />
      <span className="hero__blob hero__blob--lavender" />
      <div className="container hero__inner">
        <div>
          <h1 id="hero-title" className="hero__title">UGENTIX</h1>
          <p className="hero__tagline">Test Smarter, Ship Stronger.</p>
          <p className="hero__sub">Give UGENTIX a name and a link: simulated visitors walk your site, and you get a report of what got in their way, who it hit, and what to fix first.</p>
          <div className="hero__actions">
            <Button to="/signup" size="lg">Get Started</Button>
          </div>
        </div>
        <ul className="hero__agents" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
          {AGENT_LIST.map((agent) => (
            <li key={agent.agent_type} className="hero-agent">
              <img className="hero-agent__img" src={agent.image} alt={`${agent.name} character`} />
              <span className="hero-agent__pill" style={{ background: agent.color }}>{agent.name}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
