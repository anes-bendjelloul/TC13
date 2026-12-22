import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { requestsApi } from '@/features/manager/api/requestsApi';
import type { RequestStatus } from '@/types/enums';
import { PageHeader } from '@/components/ui/PageHeader';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { RequestStatusBadge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';

const STATUS_FILTERS: Array<{ label: string; value: RequestStatus | '' }> = [
  { label: 'All', value: '' },
  { label: 'Draft', value: 'DRAFT' },
  { label: 'Submitted', value: 'SUBMITTED' },
  { label: 'Clarification Requested', value: 'NEEDS_CLARIFICATION' },
  { label: 'Approved', value: 'APPROVED' },
  { label: 'Rejected', value: 'REJECTED' },
  { label: 'Cancelled', value: 'CANCELLED' },
];

export function RequestsListPage() {
  const [statusFilter, setStatusFilter] = useState<RequestStatus | ''>('');

  const { data, isLoading, isError } = useQuery({
    queryKey: ['requests', { status: statusFilter, page: 1, size: 50 }],
    queryFn: () => requestsApi.listRequests({ status: statusFilter, page: 1, size: 50 }),
  });

  const requests = data?.items ?? [];

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Recruitment Requests"
        subtitle="Express hiring needs, respond to HR clarifications, and track approvals."
        actions={
          <Link to="/requests/new">
            <Button>
              <Plus className="h-4 w-4" />
              New Request
            </Button>
          </Link>
        }
      />

      {/* Status Filter Pills */}
      <div className="mb-5 flex flex-wrap gap-2">
        {STATUS_FILTERS.map((filter) => {
          const active = statusFilter === filter.value;
          return (
            <button
              key={filter.label}
              type="button"
              onClick={() => setStatusFilter(filter.value)}
              className={`cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? 'bg-[var(--doxa-obsidian)] text-white'
                  : 'border border-[var(--doxa-border)] bg-white text-[var(--doxa-text-secondary)] hover:bg-[var(--doxa-surface-muted)]'
              }`}
            >
              {filter.label}
            </button>
          );
        })}
      </div>

      {isLoading ? (
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading recruitment requests...</p>
        </Card>
      ) : isError ? (
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">
            Unable to load recruitment requests. Please try again.
          </p>
        </Card>
      ) : requests.length === 0 ? (
        <EmptyState
          title="No recruitment requests found"
          description="Create a recruitment request to specify the role, headcount, and required skills."
          action={
            <Link to="/requests/new">
              <Button>
                <Plus className="h-4 w-4" />
                Create Request
              </Button>
            </Link>
          }
        />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface-muted)] text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                  <th className="px-5 py-3.5">Role Title</th>
                  <th className="px-5 py-3.5">Positions</th>
                  <th className="px-5 py-3.5">Contract</th>
                  <th className="px-5 py-3.5">Urgency</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--doxa-border-subtle)]">
                {requests.map((req) => (
                  <tr
                    key={req.id}
                    className="transition-colors hover:bg-[var(--doxa-surface-muted)]/60"
                  >
                    <td className="px-5 py-4 font-semibold text-[var(--doxa-text-primary)]">
                      {req.title}
                    </td>
                    <td className="px-5 py-4 text-[var(--doxa-text-secondary)]">
                      {req.number_of_positions}
                    </td>
                    <td className="px-5 py-4 text-[var(--doxa-text-secondary)]">
                      {req.contract_type ?? '—'}
                    </td>
                    <td className="px-5 py-4 text-[var(--doxa-text-secondary)]">
                      {req.urgency ?? '—'}
                    </td>
                    <td className="px-5 py-4">
                      <RequestStatusBadge status={req.status} />
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        to={`/requests/${req.id}`}
                        className="text-xs font-semibold text-[var(--doxa-focus-green)] hover:underline"
                      >
                        Open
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
