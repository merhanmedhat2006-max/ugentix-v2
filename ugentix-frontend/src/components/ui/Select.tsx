import { forwardRef, useId, type SelectHTMLAttributes } from 'react';
import './ui.css';

export interface SelectOption { value: string; label: string }

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  options: SelectOption[];
  placeholder?: string;
  hint?: string;
  error?: string;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { label, options, placeholder, hint, error, id, className, ...rest }, ref,
) {
  const autoId = useId();
  const selectId = id ?? autoId;
  const describedBy = error ? `${selectId}-error` : hint ? `${selectId}-hint` : undefined;
  return (
    <div className={`ux-field ${className ?? ''}`}>
      <label htmlFor={selectId} className="ux-label">{label}</label>
      <select
        ref={ref}
        id={selectId}
        className={`ux-control ux-control--select${error ? ' ux-control--error' : ''}`}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        {...rest}
      >
        {placeholder && <option value="">{placeholder}</option>}
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      {error ? <p id={`${selectId}-error`} className="ux-field__error" role="alert">{error}</p>
        : hint ? <p id={`${selectId}-hint`} className="ux-field__hint">{hint}</p> : null}
    </div>
  );
});
