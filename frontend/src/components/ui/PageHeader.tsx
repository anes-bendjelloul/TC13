import type { ReactNode } from 'react';

export function PageHeader({
  title,
  subtitle,
  actions,
  backLink,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  backLink?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {backLink && <div className="mb-2">{backLink}</div>}
        <h1 className="text-2xl font-bold tracking-[-0.02em] text-[var(--doxa-text-primary)]">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-1 text-sm text-[var(--doxa-text-secondary)]">{subtitle}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}
