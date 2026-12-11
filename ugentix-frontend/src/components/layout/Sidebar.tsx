import { NavLink } from 'react-router-dom';
import { ACCOUNT_NAV, APP_NAV } from '../../config/navigation';
import { Icon } from '../../icons';
import { LanguageSwitcher } from './LanguageSwitcher';
import { Logo } from './Logo';
import './layout.css';

/** Authenticated application sidebar (desktop and laptop). */
export function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar__brand"><Logo to="/dashboard" /></div>
      <nav className="sidebar__nav" aria-label="Application">
        {APP_NAV.map((item) => (
          <NavLink key={item.to} to={item.to} className={({ isActive }) => `sidebar__link${isActive ? ' is-active' : ''}`}>
            <Icon name={item.icon} />
            {item.label}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar__footer">
        <div style={{ padding: '0 var(--space-3) var(--space-2)' }}><LanguageSwitcher /></div>
        {ACCOUNT_NAV.map((item) => (
          <NavLink key={item.to} to={item.to} className={({ isActive }) => `sidebar__link${isActive ? ' is-active' : ''}`}>
            <Icon name={item.icon} />
            {item.label}
          </NavLink>
        ))}
        <NavLink to="/" className="sidebar__link">
          <Icon name="home" />
          Back to website
        </NavLink>
      </div>
    </aside>
  );
}
