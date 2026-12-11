import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Icon, type IconName } from '../../icons';
import './ui.css';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';
type Size = 'sm' | 'md' | 'lg';

interface CommonProps {
  variant?: Variant;
  size?: Size;
  icon?: IconName;
  loading?: boolean;
  fullWidth?: boolean;
  children: ReactNode;
}

type ButtonProps = CommonProps & ButtonHTMLAttributes<HTMLButtonElement> & { to?: undefined };
type LinkButtonProps = CommonProps & { to: string; className?: string };

/** Renders a <button>, or a router <Link> styled as a button when `to` is given. */
export function Button(props: ButtonProps | LinkButtonProps) {
  const { variant = 'primary', size = 'md', icon, loading, fullWidth, children } = props;
  const base = `ux-btn ux-btn--${variant} ux-btn--${size}${fullWidth ? ' ux-btn--full' : ''}`;
  const content = (
    <>
      {loading ? <span className="ux-spinner ux-spinner--inline" aria-hidden="true" /> : icon && <Icon name={icon} size={18} />}
      <span>{children}</span>
    </>
  );

  if (props.to !== undefined) {
    return <Link to={props.to} className={`${base} ${props.className ?? ''}`}>{content}</Link>;
  }

  const {
    variant: _v, size: _s, icon: _i, loading: _l, fullWidth: _f, children: _c, to: _t,
    className, disabled, type = 'button', ...rest
  } = props;
  void [_v, _s, _i, _l, _f, _c, _t];
  return (
    <button type={type} className={`${base} ${className ?? ''}`} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {content}
    </button>
  );
}
