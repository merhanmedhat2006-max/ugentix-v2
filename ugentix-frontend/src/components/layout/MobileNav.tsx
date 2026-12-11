import { useEffect } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Button } from '../ui';
import { Icon } from '../../icons';
import type { NavItem } from '../../config/navigation';
import { Logo } from './Logo';
import './layout.css';

interface MobileNavProps {
  open: boolean;
  onClose: () => void;
  items: NavItem[];
  cta?: { label: string; to: string };
  secondaryCta?: { label: string; to: string };
}

/** Slide-in navigation drawer for tablet and mobile. Closes on route change and Escape. */
export function MobileNav({ open, onClose, items, cta, secondaryCta }: MobileNavProps) {
  const location = useLocation();

  useEffect(() => { onClose(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev; };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="mobile-nav" role="dialog" aria-modal="true" aria-label="Navigation menu">
      <div className="mobile-nav__backdrop" onClick={onClose} />
      <div className="mobile-nav__panel">
        <div className="mobile-nav__header">
          <Logo />
          <button type="button" className="ux-icon-btn" onClick={onClose} aria-label="Close menu" autoFocus>
            <Icon name="close" />
          </button>
        </div>
        <nav className="mobile-nav__links" aria-label="Mobile">
          {items.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'} className={({ isActive }) => `mobile-nav__link${isActive ? ' is-active' : ''}`}>
              <Icon name={item.icon} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        {secondaryCta && <Button to={secondaryCta.to} variant="secondary" fullWidth>{secondaryCta.label}</Button>}
        {cta && <Button to={cta.to} fullWidth>{cta.label}</Button>}
      </div>
    </div>
  );
}
