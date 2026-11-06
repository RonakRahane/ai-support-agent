"use client";

import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import { useId } from "react";
import { cn } from "./cn";

export const FIELD_BASE =
  "w-full rounded-lg border bg-base px-2.5 sm:px-3 py-1.5 sm:py-2 text-[12px] sm:text-[13px] text-foreground " +
  "placeholder:text-[11px] sm:placeholder:text-[12px] placeholder:text-muted/50 outline-none transition-colors";

const FIELD_TONE = {
  normal: "border-ghost focus:border-subtle",
  invalid: "border-danger focus:border-danger",
};

const FIELD_DISABLED = "disabled:opacity-60 disabled:cursor-not-allowed";

interface FieldFrameProps {
  label?: ReactNode;
  hint?: ReactNode;
  error?: ReactNode;
  required?: boolean;
  className?: string;
}

function FieldFrame({
  id,
  describedBy,
  label,
  hint,
  error,
  required,
  className,
  children,
}: FieldFrameProps & {
  id: string;
  describedBy?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && (
        <label htmlFor={id} className="block text-xs font-medium text-foreground">
          {label}
          {required && (
            <span className="text-danger ml-0.5" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      {children}
      {error ? (
        // role=alert announces the error as soon as it appears.
        <p id={describedBy} role="alert" className="text-[11px] text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={describedBy} className="text-[11px] text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

function useFieldIds(explicit?: string) {
  const generated = useId();
  const id = explicit ?? generated;
  return { id, describedBy: `${id}-description` };
}

export interface InputProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "className">,
    FieldFrameProps {
  inputClassName?: string;
}

export function Input({
  label,
  hint,
  error,
  required,
  className,
  inputClassName,
  id: explicitId,
  ...props
}: InputProps) {
  const { id, describedBy } = useFieldIds(explicitId);
  const described = error || hint ? describedBy : undefined;

  return (
    <FieldFrame
      id={id}
      describedBy={described}
      label={label}
      hint={hint}
      error={error}
      required={required}
      className={className}
    >
      <input
        {...props}
        id={id}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={described}
        className={cn(
          FIELD_BASE,
          "h-8 sm:h-9",
          error ? FIELD_TONE.invalid : FIELD_TONE.normal,
          FIELD_DISABLED,
          inputClassName,
        )}
      />
    </FieldFrame>
  );
}

export interface TextareaProps
  extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "className">,
    FieldFrameProps {
  textareaClassName?: string;
}

export function Textarea({
  label,
  hint,
  error,
  required,
  className,
  textareaClassName,
  id: explicitId,
  rows = 3,
  ...props
}: TextareaProps) {
  const { id, describedBy } = useFieldIds(explicitId);
  const described = error || hint ? describedBy : undefined;

  return (
    <FieldFrame
      id={id}
      describedBy={described}
      label={label}
      hint={hint}
      error={error}
      required={required}
      className={className}
    >
      <textarea
        {...props}
        id={id}
        rows={rows}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={described}
        className={cn(
          FIELD_BASE,
          "resize-y",
          error ? FIELD_TONE.invalid : FIELD_TONE.normal,
          FIELD_DISABLED,
          textareaClassName,
        )}
      />
    </FieldFrame>
  );
}

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps
  extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "className" | "children">,
    FieldFrameProps {
  options: SelectOption[];
  // A disabled first option, so the placeholder cannot be submitted as a value.
  placeholder?: string;
  selectClassName?: string;
}

export function Select({
  label,
  hint,
  error,
  required,
  className,
  selectClassName,
  options,
  placeholder,
  id: explicitId,
  ...props
}: SelectProps) {
  const { id, describedBy } = useFieldIds(explicitId);
  const described = error || hint ? describedBy : undefined;

  return (
    <FieldFrame
      id={id}
      describedBy={described}
      label={label}
      hint={hint}
      error={error}
      required={required}
      className={className}
    >
      {/* Our own arrow: the native one differs per platform and ignores the theme. */}
      <div className="relative">
        <select
          {...props}
          id={id}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={described}
          className={cn(
            FIELD_BASE,
            "h-8 sm:h-9 appearance-none pr-8 sm:pr-9",
            error ? FIELD_TONE.invalid : FIELD_TONE.normal,
            FIELD_DISABLED,
            selectClassName,
          )}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((option) => (
            <option
              key={option.value}
              value={option.value}
              disabled={option.disabled}
            >
              {option.label}
            </option>
          ))}
        </select>
        <svg
          aria-hidden
          viewBox="0 0 16 16"
          className="pointer-events-none absolute right-2.5 sm:right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="m4 6 4 4 4-4" />
        </svg>
      </div>
    </FieldFrame>
  );
}
