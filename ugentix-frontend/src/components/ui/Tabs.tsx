import { useRef, type KeyboardEvent, type ReactNode } from 'react';
import './ui.css';

export interface TabItem { id: string; label: ReactNode; color?: string }

interface TabsProps {
  tabs: TabItem[];
  active: string;
  onChange: (id: string) => void;
  label: string;
  idPrefix: string;
}

/** Accessible tab list (arrow keys, Home, End). The caller renders the panel with role="tabpanel". */
export function Tabs({ tabs, active, onChange, label, idPrefix }: TabsProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: KeyboardEvent, i: number) => {
    const move = (n: number) => { const t = (n + tabs.length) % tabs.length; onChange(tabs[t].id); refs.current[t]?.focus(); };
    if (e.key === 'ArrowRight') { e.preventDefault(); move(i + 1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); move(i - 1); }
    if (e.key === 'Home') { e.preventDefault(); move(0); }
    if (e.key === 'End') { e.preventDefault(); move(tabs.length - 1); }
  };
  return (
    <div className="ux-tabs" role="tablist" aria-label={label}>
      {tabs.map((t, i) => (
        <button
          key={t.id} ref={(el) => { refs.current[i] = el; }} type="button" role="tab" id={`${idPrefix}-tab-${t.id}`}
          aria-selected={t.id === active} aria-controls={`${idPrefix}-panel`} tabIndex={t.id === active ? 0 : -1}
          className={`ux-tab${t.id === active ? ' is-active' : ''}`} style={t.id === active && t.color ? { background: t.color } : undefined}
          onClick={() => onChange(t.id)} onKeyDown={(e) => onKey(e, i)}
        >{t.label}</button>
      ))}
    </div>
  );
}
