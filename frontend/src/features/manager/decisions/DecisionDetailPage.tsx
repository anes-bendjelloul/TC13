import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ArrowLeft, CheckCircle2, Info } from 'lucide-react';
import { decisionsApi } from '@/features/manager/api/decisionsApi';
import { ApiError } from '@/lib/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';

export function DecisionDetailPage() {
  const { decisionId } = useParams<{ decisionId: string }>();
  const queryClient = useQueryClient();
  const [approveError, setApproveError] = useState<string | null>(null);

  const decisionQuery = useQuery({
    queryKey: ['decision', decisionId],
    queryFn: () => decisionsApi.getDecision(decisionId!),
    enabled: Boolean(decisionId),
  });

  const decision = decisionQuery.data;

  const synthesisQuery = useQuery({
    queryKey: ['synthesis', decision?.application_id],
    queryFn: () => decisionsApi.getSynthesis(decision!.application_id),
    enabled: Boolean(decision?.application_id),
  });

  const approveMutation = useMutation({
    mutationFn: () => decisionsApi.approveDecision(decisionId!),
    onSuccess: () => {
      setApproveError(null);
      void queryClient.invalidateQueries({ queryKey: ['decision', decisionId] });
      void queryClient.invalidateQueries({ queryKey: ['decisions'] });
    },
    onError: (err) => {
      setApproveError(err instanceof ApiError ? err.message : 'Approval failed.');
    },
  });

  if (decisionQuery.isLoading) {
    return (
      <div className="mx-auto max-w-5xl">
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading decision...</p>
        </Card>
      </div>
    );
  }

  if (!decision) {
    return (
      <div className="mx-auto max-w-5xl">
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">Decision not found.</p>
        </Card>
      </div>
    );
  }

  const synthesis = synthesisQuery.data;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title={`Decision Review: ${decision.decision}`}
        subtitle={`Recorded on ${new Date(decision.decided_at).toLocaleString()}`}
        backLink={
          <Link
            to="/decisions"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-text-secondary)] hover:text-[var(--doxa-text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to decisions
          </Link>
        }
        actions={
          <div className="flex items-center gap-2.5">
            <Badge tone={decision.is_final ? 'green' : 'amber'}>
              {decision.is_final ? 'Finalized' : 'Awaiting Manager Approval'}
            </Badge>
            {!decision.is_final && (
              <Button
                disabled={approveMutation.isPending}
                onClick={() => approveMutation.mutate()}
              >
                <CheckCircle2 className="h-4 w-4" />
                {approveMutation.isPending ? 'Approving...' : 'Approve & Finalize'}
              </Button>
            )}
          </div>
        }
      />

      {approveError && (
        <div className="rounded-[var(--doxa-radius-md)] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {approveError}
        </div>
      )}

      <Card className="space-y-3">
        <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">HR Decision Rationale</h2>
        <p className="text-sm text-[var(--doxa-text-secondary)]">
          {decision.reason || 'No rationale provided.'}
        </p>
      </Card>

      {synthesis && (
        <>
          {/* Weighted Scores & Advisory Notice */}
          <div className="grid gap-4 sm:grid-cols-3">
            <Card className="p-5">
              <p className="text-xs font-semibold uppercase text-[var(--doxa-text-muted)]">
                Evaluator Weighted Score
              </p>
              <p className="mt-2 text-2xl font-bold text-[var(--doxa-text-primary)]">
                {synthesis.evaluator_weighted_score !== null
                  ? `${synthesis.evaluator_weighted_score.toFixed(2)} / 5`
                  : '—'}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs font-semibold uppercase text-[var(--doxa-text-muted)]">
                Manager Weighted Score
              </p>
              <p className="mt-2 text-2xl font-bold text-[var(--doxa-text-primary)]">
                {synthesis.manager_weighted_score !== null
                  ? `${synthesis.manager_weighted_score.toFixed(2)} / 5`
                  : '—'}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs font-semibold uppercase text-[var(--doxa-text-muted)]">
                AI Advisory Match
              </p>
              <p className="mt-2 text-2xl font-bold text-[var(--doxa-text-primary)]">
                {synthesis.latest_match_score !== null && synthesis.latest_match_score !== undefined
                  ? `${synthesis.latest_match_score.toFixed(1)}%`
                  : '—'}
              </p>
            </Card>
          </div>

          <div className="flex items-start gap-2.5 rounded-[var(--doxa-radius-md)] border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
            <span>{synthesis.ai_notice}</span>
          </div>

          {/* Criteria Breakdown */}
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
                Criteria Synthesis
              </h2>
              {synthesis.flagged_criteria.length > 0 && (
                <Badge tone="amber">
                  <AlertTriangle className="mr-1 h-3 w-3" />
                  {synthesis.flagged_criteria.length} disagreement
                  {synthesis.flagged_criteria.length > 1 ? 's' : ''}
                </Badge>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface-muted)] text-xs font-semibold uppercase text-[var(--doxa-text-muted)]">
                    <th className="px-4 py-3">Criterion</th>
                    <th className="px-4 py-3">Weight</th>
                    <th className="px-4 py-3">Evaluator Avg</th>
                    <th className="px-4 py-3">Manager Score</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--doxa-border-subtle)]">
                  {synthesis.criteria.map((c) => (
                    <tr key={c.criterion_id}>
                      <td className="px-4 py-3 font-medium text-[var(--doxa-text-primary)]">
                        {c.value}
                        {c.is_mandatory && (
                          <span className="ml-2 text-[11px] font-semibold text-[var(--doxa-focus-green)]">
                            Mandatory
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-[var(--doxa-text-secondary)]">
                        {c.weight !== null ? `${(c.weight * 100).toFixed(1)}%` : '—'}
                      </td>
                      <td className="px-4 py-3 text-[var(--doxa-text-secondary)]">
                        {c.evaluator_avg_score !== null ? c.evaluator_avg_score.toFixed(1) : '—'}
                      </td>
                      <td className="px-4 py-3 text-[var(--doxa-text-secondary)]">
                        {c.manager_score !== null ? c.manager_score.toFixed(1) : '—'}
                      </td>
                      <td className="px-4 py-3">
                        {c.disagreement ? (
                          <Badge tone="amber">Disagreement</Badge>
                        ) : (
                          <Badge tone="green">Aligned</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
