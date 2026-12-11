import { Outlet } from 'react-router-dom';
import { Footer } from './Footer';
import { Navbar } from './Navbar';
import './layout.css';

export function PublicLayout() {
  return (
    <div className="public-layout">
      <a href="#main" className="skip-link">Skip to content</a>
      <Navbar />
      <main id="main" className="public-layout__main"><Outlet /></main>
      <Footer />
    </div>
  );
}
