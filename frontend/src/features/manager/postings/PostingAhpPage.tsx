import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle2, Lock, Save, AlertTriangle } from 'lucide-react';
import { postingsApi } from '@/features/manager/api/postingsApi';
import { ApiError } from '@/lib/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge, PostingStatusBadge } from '@/components/ui/Badge';

const SAATY_OPTIONS: Array<{ label: string; value: number }> = [
  { label: '9 — Extremely more important', value: 9 },
  { label: '7 — Very strongly more important', value: 7 },
  { label: '5 — Strongly more important', value: 5 },
  { label: '3 — Moderately more important', value: 3 },
  { label: '1 — Equal importance', value: 1 },
  { label: '1/3 — Moderately less important', value: 1 / 3 },
  { label: '1/5 — Strongly less important', value: 1 / 5 },
  { label: '1/7 — Very strongly less important', value: 1 / 7 },
  { label: '1/9 — Extremely less important', value: 1 / 9 },
];

function createIdentityMatrix(size: number): number[][] {
  return Array.from({ length: size }, (_, i) =>
    Array.from({ length: size }, (_, j) => (i === j ? 1 : 1)),
  );
}

export function PostingAhpPage() {
  const { postingId } = useParams<{ postingId: string }>();
  const queryClient = useQueryClient();

  const postingQuery = useQuery({
    queryKey: ['posting', postingId],
    queryFn: () => postingsApi.getPosting(postingId!),
    enabled: Boolean(postingId),
  });

  const ahpQuery = useQuery({
    queryKey: ['posting-ahp', postingId],
    queryFn: () => postingsApi.getAhp(postingId!),
    enabled: Boolean(postingId),
  });

  const [matrix, setMatrix] = useState<number[][]>([]);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const criteria = postingQuery.data?.criteria ?? [];
  const ahp = ahpQuery.data;

  useEffect(() => {
    if (ahp?.matrix && ahp.matrix.length === criteria.length && criteria.length > 0) {
      setMatrix(ahp.matrix.map((row) => [...row]));
    } else if (criteria.length > 0) {
      setMatrix(createIdentityMatrix(criteria.length));
    }
  }, [ahp, criteria.length]);

  const saveMutation = useMutation({
    mutationFn: () =>
      postingsApi.saveAhp(postingId!, {
        criteria_ids: criteria.map((c) => c.id),
        matrix,
      }),
    onSuccess: (updated) => {
      setSaveError(null);
      setSaveMessage(
        updated.is_consistent
          ? `Weights computed (CR = ${updated.consistency_ratio.toFixed(3)} ≤ 0.10). Ready for HR validation.`
          : `Saved, but Consistency Ratio is ${updated.consistency_ratio.toFixed(3)} (> 0.10). Please adjust comparisons.`,
      );
      void queryClient.invalidateQueries({ queryKey: ['posting-ahp', postingId] });
      void queryClient.invalidateQueries({ queryKey: ['posting', postingId] });
    },
    onError: (err) => {
      setSaveMessage(null);
      setSaveError(err instanceof ApiError ? err.message : 'Failed to save AHP matrix.');
    },
  });

  const handleCellChange = (i: number, j: number, value: number) => {
    setSaveMessage(null);
    setSaveError(null);
    setMatrix((prev) => {
      const next = prev.map((row) => [...row]);
      next[i][j] = value;
      next[j][i] = Number((1 / value).toFixed(6));
      return next;
    });
  };

  if (postingQuery.isLoading) {
    return (
      <div className="mx-auto max-w-5xl">
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading job posting...</p>
        </Card>
      </div>
    );
  }

  const posting = postingQuery.data;
  if (!posting) {
    return (
      <div className="mx-auto max-w-5xl">
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">Job posting not found.</p>
        </Card>
      </div>
    );
  }

  const isLocked = Boolean(posting.locked || ahp?.locked);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title={posting.title}
        subtitle={`Version ${posting.version}${posting.location ? ` · ${posting.location}` : ''}`}
        backLink={
          <Link
            to="/postings"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-text-secondary)] hover:text-[var(--doxa-text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to job postings
          </Link>
        }
        actions={<PostingStatusBadge status={posting.status} />}
      />

      {/* AHP Status Summary */}
      <Card className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
              AHP Pairwise Weighting
            </h2>
            {isLocked && (
              <Badge tone="neutral">
                <Lock className="mr-1 h-3 w-3" />
                Locked
              </Badge>
            )}
            {ahp?.validated && (
              <Badge tone="green">
                <CheckCircle2 className="mr-1 h-3 w-3" />
                HR Validated
              </Badge>
            )}
          </div>
          <p className="text-xs text-[var(--doxa-text-secondary)]">
            Compare each pair of criteria to compute normalized weights. Consistency Ratio (CR) must
            be ≤ 0.10 before HR can validate and publish.
          </p>
        </div>

        {ahp && (
          <div className="flex items-center gap-4 rounded-[var(--doxa-radius-md)] bg-[var(--doxa-surface-muted)] px-4 py-2.5">
            <div>
              <p className="text-[11px] font-semibold uppercase text-[var(--doxa-text-muted)]">
                Consistency Ratio
              </p>
              <p
                className={`text-lg font-bold ${
                  ahp.is_consistent ? 'text-emerald-700' : 'text-amber-700'
                }`}
              >
                {ahp.consistency_ratio.toFixed(3)}
              </p>
            </div>
            <Badge tone={ahp.is_consistent ? 'green' : 'amber'}>
              {ahp.is_consistent ? 'Consistent (≤ 0.10)' : 'Inconsistent (> 0.10)'}
            </Badge>
          </div>
        )}
      </Card>

      {/* Criteria & Computed Weights */}
      <Card className="space-y-4">
        <h3 className="text-sm font-bold text-[var(--doxa-text-primary)]">
          Posting Criteria & Computed Weights ({criteria.length})
        </h3>
        {criteria.length === 0 ? (
          <p className="text-sm text-[var(--doxa-text-secondary)]">
            The recruiter has not added evaluation criteria to this posting yet.
          </p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2">
            {criteria.map((c, index) => {
              const weight = ahp?.weights?.[c.id] ?? c.weight;
              return (
                <div
                  key={c.id}
                  className="flex items-center justify-between rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border-subtle)] px-3.5 py-2.5"
                >
                  <div className="min-w-0 pr-2">
                    <p className="truncate text-sm font-semibold text-[var(--doxa-text-primary)]">
                      C{index + 1}: {c.value}
                    </p>
                    <p className="text-xs text-[var(--doxa-text-muted)]">
                      {c.category ?? 'General'} {c.is_mandatory ? '· Mandatory' : ''}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-full bg-[var(--doxa-surface-muted)] px-2.5 py-1 text-xs font-bold text-[var(--doxa-text-primary)]">
                    {weight !== null && weight !== undefined
                      ? `${(weight * 100).toFixed(1)}%`
                      : '—'}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* Pairwise Matrix Editor */}
      {criteria.length >= 2 && matrix.length === criteria.length && (
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-[var(--doxa-text-primary)]">
              Pairwise Comparison Matrix
            </h3>
            {!isLocked && (
              <Button
                size="sm"
                disabled={saveMutation.isPending}
                onClick={() => saveMutation.mutate()}
              >
                <Save className="h-3.5 w-3.5" />
                {saveMutation.isPending ? 'Computing...' : 'Compute & Save Weights'}
              </Button>
            )}
          </div>

          {saveMessage && (
            <div className="flex items-center gap-2 rounded-[var(--doxa-radius-md)] border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{saveMessage}</span>
            </div>
          )}

          {saveError && (
            <div className="flex items-center gap-2 rounded-[var(--doxa-radius-md)] border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{saveError}</span>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface-muted)]">
                  <th className="p-2.5 text-left font-semibold text-[var(--doxa-text-secondary)]">
                    Criterion
                  </th>
                  {criteria.map((c, j) => (
                    <th
                      key={c.id}
                      className="p-2.5 text-center font-semibold text-[var(--doxa-text-secondary)]"
                      title={c.value}
                    >
                      C{j + 1}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--doxa-border-subtle)]">
                {criteria.map((rowCrit, i) => (
                  <tr key={rowCrit.id}>
                    <td className="p-2.5 font-semibold text-[var(--doxa-text-primary)]">
                      C{i + 1}: {rowCrit.value}
                    </td>
                    {criteria.map((colCrit, j) => {
                      if (i === j) {
                        return (
                          <td
                            key={colCrit.id}
                            className="bg-[var(--doxa-surface-muted)] p-2 text-center font-bold text-[var(--doxa-text-muted)]"
                          >
                            1
                          </td>
                        );
                      }
                      if (i > j) {
                        const val = matrix[i][j];
                        return (
                          <td
                            key={colCrit.id}
                            className="p-2 text-center text-[var(--doxa-text-muted)]"
                          >
                            {val >= 1 ? val.toFixed(0) : `1/${Math.round(1 / val)}`}
                          </td>
                        );
                      }
                      return (
                        <td key={colCrit.id} className="p-1.5">
                          <select
                            disabled={isLocked}
                            value={matrix[i][j]}
                            onChange={(e) => handleCellChange(i, j, Number(e.target.value))}
                            className="h-8 w-full min-w-[110px] rounded border border-[var(--doxa-border)] bg-white px-1.5 text-xs outline-none focus:border-[var(--doxa-focus-green)] disabled:bg-[var(--doxa-surface-muted)]"
                          >
                            {SAATY_OPTIONS.map((opt) => (
                              <option key={opt.label} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
