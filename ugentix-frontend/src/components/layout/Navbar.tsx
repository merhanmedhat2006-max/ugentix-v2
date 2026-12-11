import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { Button } from '../ui';
import { PUBLIC_NAV } from '../../config/navigation';
import { Icon } from '../../icons';
import { LanguageSwitcher } from './LanguageSwitcher';
import { Logo } from './Logo';
import { MobileNav } from './MobileNav';
import './layout.css';

/** Public website navbar with responsive mobile menu. */
export function Navbar() {
  const [open, setOpen] = useState(false);
  return (
    <header className="navbar">
      <div className="container navbar__inner">
        <Logo />
        <nav className="navbar__links" aria-label="Main">
          {PUBLIC_NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'} className={({ isActive }) => `navbar__link${isActive ? ' is-active' : ''}`}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="navbar__actions">
          <LanguageSwitcher />
          <Button to="/login" size="sm" variant="secondary" className="navbar__login">Log in</Button>
          <Button to="/signup" size="sm" className="navbar__cta">Get Started</Button>
          <button type="button" className="ux-icon-btn navbar__toggle" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}>
            <Icon name="menu" />
          </button>
        </div>
      </div>
      <MobileNav open={open} onClose={() => setOpen(false)} items={PUBLIC_NAV} cta={{ label: 'Get Started', to: '/signup' }} secondaryCta={{ label: 'Log in', to: '/login' }} />
    </header>
  );
}
