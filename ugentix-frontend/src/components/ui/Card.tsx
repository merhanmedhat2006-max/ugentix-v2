import type { HTMLAttributes, ReactNode } from 'react';
import './ui.css';

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  title?: string;
  actions?: ReactNode;
  padding?: 'none' | 'md' | 'lg';
  accentColor?: string;
}

export function Card({ title, actions, padding = 'md', accentColor, className, children, style, ...rest }: CardProps) {
  return (
    <div
      className={`ux-card ux-card--pad-${padding} ${className ?? ''}`}
      style={accentColor ? { ...style, borderTop: `4px solid ${accentColor}` } : style}
      {...rest}
    >
      {(title || actions) && (
        <div className="ux-card__header">
          {title && <h3 className="ux-card__title">{title}</h3>}
          {actions}
        </div>
      )}
      {children}
    </div>
  );
}
