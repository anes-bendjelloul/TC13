import type { ReactNode } from 'react';

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[var(--doxa-radius-lg)] border border-dashed border-[var(--doxa-border)] bg-[var(--doxa-surface)] px-6 py-12 text-center">
      <h3 className="text-base font-semibold text-[var(--doxa-text-primary)]">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-[var(--doxa-text-secondary)]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
