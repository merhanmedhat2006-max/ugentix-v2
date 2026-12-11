import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { ACCOUNT_NAV, APP_NAV } from '../../config/navigation';
import { Icon } from '../../icons';
import { LanguageSwitcher } from './LanguageSwitcher';
import { Logo } from './Logo';
import { MobileNav } from './MobileNav';
import { Sidebar } from './Sidebar';
import './layout.css';

/** Authenticated layout: sidebar on laptop and up, top bar with drawer below that. */
export function AppLayout() {
  const [open, setOpen] = useState(false);
  return (
    <div className="app-layout">
      <a href="#main" className="skip-link">Skip to content</a>
      <Sidebar />
      <div className="app-layout__body">
        <header className="app-topbar">
          <Logo to="/dashboard" />
          <LanguageSwitcher />
          <button type="button" className="ux-icon-btn" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}>
            <Icon name="menu" />
          </button>
        </header>
        <MobileNav open={open} onClose={() => setOpen(false)} items={[...APP_NAV, ...ACCOUNT_NAV]} />
        <main id="main" className="app-layout__main"><Outlet /></main>
      </div>
    </div>
  );
}
