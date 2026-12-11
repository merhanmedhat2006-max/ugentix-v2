import { forwardRef, useId, type TextareaHTMLAttributes } from 'react';
import './ui.css';

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string;
  hint?: string;
  error?: string;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { label, hint, error, id, className, ...rest }, ref,
) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  const describedBy = error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined;
  return (
    <div className={`ux-field ${className ?? ''}`}>
      <label htmlFor={fieldId} className="ux-label">{label}</label>
      <textarea
        ref={ref}
        id={fieldId}
        className={`ux-control ux-control--textarea${error ? ' ux-control--error' : ''}`}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        {...rest}
      />
      {error ? <p id={`${fieldId}-error`} className="ux-field__error" role="alert">{error}</p>
        : hint ? <p id={`${fieldId}-hint`} className="ux-field__hint">{hint}</p> : null}
    </div>
  );
});
