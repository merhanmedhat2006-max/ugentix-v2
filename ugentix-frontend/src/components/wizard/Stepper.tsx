import './wizard.css';

interface Props {
  steps: readonly { id: string; title: string }[];
  current: number;
  maxReached: number;
  onGo: (index: number) => void;
}

/** Step indicator. Steps already reached can be revisited; later steps unlock through Next. */
export function Stepper({ steps, current, maxReached, onGo }: Props) {
  return (
    <nav aria-label="Test configuration steps">
      <p className="stepper__summary">Step {current + 1} of {steps.length}: <strong>{steps[current].title}</strong></p>
      <ol className="stepper">
        {steps.map((s, i) => (
          <li key={s.id} className={`stepper__item${i === current ? ' is-current' : ''}${i < current || (i <= maxReached && i !== current) ? ' is-done' : ''}`}>
            <button type="button" className="stepper__btn" disabled={i > maxReached} onClick={() => onGo(i)} aria-current={i === current ? 'step' : undefined}>
              <span className="stepper__num">{i + 1}</span>
              <span className="stepper__title">{s.title}</span>
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
