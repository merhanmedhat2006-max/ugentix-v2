import { Badge, Button, Card } from '../ui';
import { Icon } from '../../icons';
import type { Plan } from '../../config/pricing';
import './pricing.css';

interface PricingCardProps {
  plan: Plan;
  currencySymbol: string;
  period: string;
  /** When false, the price is labelled as a placeholder. */
  finalized: boolean;
  ctaTo?: string;
}

/** Reusable plan card. Pricing values come from the config, never hardcoded here. */
export function PricingCard({ plan, currencySymbol, period, finalized, ctaTo = '/signup' }: PricingCardProps) {
  return (
    <Card padding="lg" className={`plan${plan.highlighted ? ' plan--highlight' : ''}`} aria-labelledby={`plan-${plan.id}`}>
      <div className="plan__top">
        <h3 id={`plan-${plan.id}`} className="plan__name">{plan.name}</h3>
        {plan.highlighted && <Badge tone="coral">Most popular</Badge>}
      </div>
      <p className="plan__tagline">{plan.tagline}</p>
      <div className="plan__price">
        {plan.price === null ? (
          <span className="plan__amount plan__amount--text">{plan.priceLabel ?? 'To be announced'}</span>
        ) : (
          <>
            <span className="plan__amount">{currencySymbol}{plan.price}</span>
            <span className="plan__period">/ {period}</span>
          </>
        )}
      </div>
      {!finalized && <Badge tone="warning">Placeholder price</Badge>}
      <ul className="plan__list">
        {plan.highlights.map((h) => <li key={h}><Icon name="check" size={16} />{h}</li>)}
      </ul>
      <div className="plan__limits">
        <h4>Limitations</h4>
        <ul>
          {plan.limitations.map((l) => <li key={l}><Icon name="minus" size={16} />{l}</li>)}
        </ul>
      </div>
      <Button to={`${ctaTo}?plan=${plan.id}`} variant={plan.highlighted ? 'primary' : 'secondary'} fullWidth>Get Started</Button>
    </Card>
  );
}
