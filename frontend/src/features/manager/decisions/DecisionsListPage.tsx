import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { decisionsApi } from '@/features/manager/api/decisionsApi';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';

export function DecisionsListPage() {
  const [pendingOnly, setPendingOnly] = useState(true);

  const { data, isLoading, isError } = useQuery({
    queryKey: ['decisions', { pending_manager_approval: pendingOnly ? true : undefined }],
    queryFn: () =>
      decisionsApi.listDecisions({
        pending_manager_approval: pendingOnly ? true : undefined,
        page: 1,
        size: 50,
      }),
  });

  const decisions = data?.items ?? [];

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Final Decisions & Approvals"
        subtitle="Review HR hiring decisions alongside evaluation synthesis and grant final manager approval."
      />

      <div className="mb-5 flex gap-2">
        <button
          type="button"
          onClick={() => setPendingOnly(true)}
          className={`cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
            pendingOnly
              ? 'bg-[var(--doxa-obsidian)] text-white'
              : 'border border-[var(--doxa-border)] bg-white text-[var(--doxa-text-secondary)]'
          }`}
        >
          Pending My Approval
        </button>
        <button
          type="button"
          onClick={() => setPendingOnly(false)}
          className={`cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
            !pendingOnly
              ? 'bg-[var(--doxa-obsidian)] text-white'
              : 'border border-[var(--doxa-border)] bg-white text-[var(--doxa-text-secondary)]'
          }`}
        >
          All Decisions
        </button>
      </div>

      {isLoading ? (
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading decisions...</p>
        </Card>
      ) : isError ? (
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">Unable to load decisions.</p>
        </Card>
      ) : decisions.length === 0 ? (
        <EmptyState
          title={pendingOnly ? 'No decisions pending your approval' : 'No decisions recorded yet'}
          description="When HR records a HIRE, REJECT, or NO_HIRE decision for one of your requests, it will appear here for your final sign-off."
        />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface-muted)] text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                  <th className="px-5 py-3.5">Decision</th>
                  <th className="px-5 py-3.5">Reason</th>
                  <th className="px-5 py-3.5">Decided At</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--doxa-border-subtle)]">
                {decisions.map((dec) => (
                  <tr key={dec.id} className="hover:bg-[var(--doxa-surface-muted)]/60">
                    <td className="px-5 py-4">
                      <Badge
                        tone={
                          dec.decision === 'HIRE'
                            ? 'green'
                            : dec.decision === 'REJECT'
                              ? 'red'
                              : 'amber'
                        }
                      >
                        {dec.decision}
                      </Badge>
                    </td>
                    <td className="max-w-md truncate px-5 py-4 text-[var(--doxa-text-secondary)]">
                      {dec.reason || '—'}
                    </td>
                    <td className="px-5 py-4 text-xs text-[var(--doxa-text-muted)]">
                      {new Date(dec.decided_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-4">
                      <Badge tone={dec.is_final ? 'green' : 'amber'}>
                        {dec.is_final ? 'Finalized' : 'Pending Manager'}
                      </Badge>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        to={`/decisions/${dec.id}`}
                        className="text-xs font-semibold text-[var(--doxa-focus-green)] hover:underline"
                      >
                        Review & Approve
                      </Link>
                    </td>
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
