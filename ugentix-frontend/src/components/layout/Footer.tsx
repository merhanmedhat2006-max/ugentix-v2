import { Link } from 'react-router-dom';
import { FOOTER_LINKS } from '../../config/landing';
import { Logo } from './Logo';
import './layout.css';

export function Footer() {
  return (
    <footer className="footer">
      <div className="container footer__inner">
        <div className="footer__brand">
          <Logo />
          <p>Test Smarter, Ship Stronger.</p>
        </div>
        <nav className="footer__cols" aria-label="Footer">
          {FOOTER_LINKS.map((col) => (
            <div key={col.heading}>
              <h4 className="footer__heading">{col.heading}</h4>
              <ul>
                {col.links.map((l) => <li key={l.to}><Link to={l.to}>{l.label}</Link></li>)}
              </ul>
            </div>
          ))}
        </nav>
      </div>
      <div className="container footer__bottom">
        <p>© {new Date().getFullYear()} UGENTIX. AI-powered browser testing for web applications.</p>
      </div>
    </footer>
  );
}
