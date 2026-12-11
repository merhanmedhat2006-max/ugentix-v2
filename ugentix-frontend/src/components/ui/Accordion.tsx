import { useId, useState } from 'react';
import { Icon } from '../../icons';
import './ui.css';

export interface AccordionItem { id: string; question: string; answer: string }

/** Single-open accordion. Buttons toggle regions with proper aria attributes. */
export function Accordion({ items }: { items: AccordionItem[] }) {
  const [openId, setOpenId] = useState<string | null>(null);
  const base = useId();
  return (
    <div className="ux-accordion">
      {items.map((item) => {
        const open = openId === item.id;
        const panelId = `${base}-${item.id}`;
        return (
          <div key={item.id} className={`ux-accordion__item${open ? ' is-open' : ''}`}>
            <h3 className="ux-accordion__heading">
              <button type="button" className="ux-accordion__trigger" aria-expanded={open} aria-controls={panelId} onClick={() => setOpenId(open ? null : item.id)}>
                <span>{item.question}</span>
                <Icon name="chevronDown" size={20} />
              </button>
            </h3>
            <div id={panelId} role="region" aria-label={item.question} hidden={!open} className="ux-accordion__panel">
              <p>{item.answer}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
