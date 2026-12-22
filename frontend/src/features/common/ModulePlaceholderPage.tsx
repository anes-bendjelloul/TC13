interface ModulePlaceholderPageProps {
  title: string;
  description: string;
  stepRange?: string;
}

export function ModulePlaceholderPage({
  title,
  description,
  stepRange,
}: ModulePlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-4xl rounded-[var(--doxa-radius-lg)] bg-[var(--doxa-surface)] p-8 shadow-sm">
      {stepRange && (
        <span className="inline-block rounded-full bg-[var(--doxa-surface-muted)] px-3 py-1 text-xs font-semibold text-[var(--doxa-text-secondary)]">
          {stepRange}
        </span>
      )}
      <h1 className="mt-3 text-2xl font-bold text-[var(--doxa-text-primary)]">{title}</h1>
      <p className="mt-2 text-sm text-[var(--doxa-text-secondary)]">{description}</p>
    </div>
  );
}
