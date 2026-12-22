import type { ButtonHTMLAttributes, ReactNode } from 'react';

type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost';
type ButtonSize = 'sm' | 'md';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-[var(--doxa-lime)] text-[var(--doxa-text-primary)] hover:bg-[var(--doxa-lime-hover)] active:bg-[var(--doxa-lime-active)]',
  secondary:
    'bg-[var(--doxa-obsidian)] text-white hover:bg-[#1e231c]',
  outline:
    'border border-[var(--doxa-border)] bg-white text-[var(--doxa-text-primary)] hover:bg-[var(--doxa-surface-muted)]',
  danger:
    'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100',
  ghost:
    'bg-transparent text-[var(--doxa-text-secondary)] hover:bg-[var(--doxa-surface-muted)] hover:text-[var(--doxa-text-primary)]',
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-xs',
  md: 'h-10 px-4 text-sm',
};

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  type = 'button',
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex cursor-pointer items-center justify-center gap-2 rounded-[var(--doxa-radius-pill)] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
