import { forwardRef, useId, type InputHTMLAttributes, type ReactNode } from 'react';
import './ui.css';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string;
  /** Element shown inside the field at the right edge, e.g. a show/hide button. */
  endAdornment?: ReactNode;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, hint, error, id, className, endAdornment, ...rest }, ref,
) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const describedBy = error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined;
  return (
    <div className={`ux-field ${className ?? ''}`}>
      <label htmlFor={inputId} className="ux-label">{label}</label>
      <div className="ux-input-wrap">
        <input
          ref={ref}
          id={inputId}
          className={`ux-control${error ? ' ux-control--error' : ''}${endAdornment ? ' ux-control--has-end' : ''}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...rest}
        />
        {endAdornment && <div className="ux-input-wrap__end">{endAdornment}</div>}
      </div>
      {error ? <p id={`${inputId}-error`} className="ux-field__error" role="alert">{error}</p>
        : hint ? <p id={`${inputId}-hint`} className="ux-field__hint">{hint}</p> : null}
    </div>
  );
});
