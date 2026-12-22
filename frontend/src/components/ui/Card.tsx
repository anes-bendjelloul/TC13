import type { ReactNode } from 'react';

export function Card({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`rounded-[var(--doxa-radius-lg)] border border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface)] p-6 shadow-xs ${className}`}
    >
      {children}
    </div>
  );
}
