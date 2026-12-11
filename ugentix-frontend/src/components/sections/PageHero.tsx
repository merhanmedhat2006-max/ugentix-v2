import type { ReactNode } from 'react';
import { Badge } from '../ui';
import './sections.css';

interface PageHeroProps {
  badge?: string;
  title: string;
  description: string;
  actions?: ReactNode;
  children?: ReactNode;
}

/** Shared header for public inner pages. */
export function PageHero({ badge, title, description, actions, children }: PageHeroProps) {
  return (
    <section className="page-hero">
      <span className="page-hero__blob page-hero__blob--pink" />
      <span className="page-hero__blob page-hero__blob--mint" />
      <div className="container page-hero__inner">
        {badge && <Badge tone="info">{badge}</Badge>}
        <h1 className="page-hero__title">{title}</h1>
        <p className="page-hero__desc">{description}</p>
        {actions && <div className="page-hero__actions">{actions}</div>}
        {children}
      </div>
    </section>
  );
}
