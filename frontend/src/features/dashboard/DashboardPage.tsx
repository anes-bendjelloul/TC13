import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AlertCircle, ArrowRight, CheckCircle2, FileText, Plus, Scale } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { ROLE_LABELS } from '@/lib/auth/permissions';
import { requestsApi } from '@/features/manager/api/requestsApi';
import { postingsApi } from '@/features/manager/api/postingsApi';
import { decisionsApi } from '@/features/manager/api/decisionsApi';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { RequestStatusBadge } from '@/components/ui/Badge';

function ManagerDashboard() {
  const { user } = useAuth();

  const requestsQuery = useQuery({
    queryKey: ['requests', { page: 1, size: 50 }],
    queryFn: () => requestsApi.listRequests({ page: 1, size: 50 }),
  });

  const postingsQuery = useQuery({
    queryKey: ['postings', { page: 1, size: 50 }],
    queryFn: () => postingsApi.listPostings({ page: 1, size: 50 }),
  });

  const pendingDecisionsQuery = useQuery({
    queryKey: ['decisions', { pending_manager_approval: true }],
    queryFn: () => decisionsApi.listDecisions({ pending_manager_approval: true, page: 1, size: 20 }),
  });

  const requests = requestsQuery.data?.items ?? [];
  const postings = postingsQuery.data?.items ?? [];
  const pendingDecisions = pendingDecisionsQuery.data?.items ?? [];

  const clarificationRequests = requests.filter((r) => r.status === 'NEEDS_CLARIFICATION');
  const draftCount = requests.filter((r) => r.status === 'DRAFT').length;
  const approvedCount = requests.filter((r) => r.status === 'APPROVED').length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-[-0.02em] text-[var(--doxa-text-primary)]">
            Welcome back, {user?.first_name}
          </h1>
          <p className="mt-1 text-sm text-[var(--doxa-text-secondary)]">
            Manager Workspace · Express hiring needs, weight AHP criteria, and approve final decisions.
          </p>
        </div>
        <Link to="/requests/new">
          <Button>
            <Plus className="h-4 w-4" />
            New Recruitment Request
          </Button>
        </Link>
      </div>

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
            My Requests
          </p>
          <p className="mt-2 text-3xl font-bold text-[var(--doxa-text-primary)]">
            {requestsQuery.isLoading ? '—' : requests.length}
          </p>
          <p className="mt-1 text-xs text-[var(--doxa-text-secondary)]">
            {draftCount} draft · {approvedCount} approved
          </p>
        </Card>

        <Card className="p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
            Clarifications Needed
          </p>
          <p className="mt-2 text-3xl font-bold text-amber-700">
            {requestsQuery.isLoading ? '—' : clarificationRequests.length}
          </p>
          <p className="mt-1 text-xs text-[var(--doxa-text-secondary)]">
            Returned by HR for details
          </p>
        </Card>

        <Card className="p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
            Job Postings
          </p>
          <p className="mt-2 text-3xl font-bold text-[var(--doxa-text-primary)]">
            {postingsQuery.isLoading ? '—' : postings.length}
          </p>
          <p className="mt-1 text-xs text-[var(--doxa-text-secondary)]">
            Linked to your approved requests
          </p>
        </Card>

        <Card className="p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
            Pending Approvals
          </p>
          <p className="mt-2 text-3xl font-bold text-[var(--doxa-focus-green)]">
            {pendingDecisionsQuery.isLoading ? '—' : pendingDecisions.length}
          </p>
          <p className="mt-1 text-xs text-[var(--doxa-text-secondary)]">
            Awaiting your final sign-off
          </p>
        </Card>
      </div>

      {/* Action Required & Recent Requests */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-amber-600" />
              <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
                Action Required
              </h2>
            </div>
            <Link
              to="/decisions"
              className="text-xs font-semibold text-[var(--doxa-focus-green)] hover:underline"
            >
              View decisions
            </Link>
          </div>

          <div className="mt-4 space-y-3">
            {clarificationRequests.map((req) => (
              <Link
                key={req.id}
                to={`/requests/${req.id}`}
                className="flex items-center justify-between rounded-[var(--doxa-radius-md)] border border-amber-200 bg-amber-50/60 p-3.5 transition-colors hover:bg-amber-50"
              >
                <div>
                  <p className="text-sm font-semibold text-[var(--doxa-text-primary)]">
                    {req.title}
                  </p>
                  <p className="mt-0.5 text-xs text-amber-800">
                    HR requested clarification — click to review and resubmit
                  </p>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 text-amber-700" />
              </Link>
            ))}

            {pendingDecisions.map((dec) => (
              <Link
                key={dec.id}
                to={`/decisions/${dec.id}`}
                className="flex items-center justify-between rounded-[var(--doxa-radius-md)] border border-[#bfe895] bg-[#f4fce9] p-3.5 transition-colors hover:bg-[#eaf9d8]"
              >
                <div>
                  <p className="text-sm font-semibold text-[var(--doxa-text-primary)]">
                    Decision: {dec.decision}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--doxa-focus-green)]">
                    Pending your final manager approval
                  </p>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 text-[var(--doxa-focus-green)]" />
              </Link>
            ))}

            {clarificationRequests.length === 0 && pendingDecisions.length === 0 && (
              <div className="flex items-center gap-2.5 rounded-[var(--doxa-radius-md)] bg-[var(--doxa-surface-muted)] p-4 text-sm text-[var(--doxa-text-secondary)]">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span>You&apos;re all caught up. No pending clarifications or approvals.</span>
              </div>
            )}
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-[var(--doxa-text-secondary)]" />
              <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
                Recent Recruitment Requests
              </h2>
            </div>
            <Link
              to="/requests"
              className="text-xs font-semibold text-[var(--doxa-focus-green)] hover:underline"
            >
              View all
            </Link>
          </div>

          <div className="mt-4 space-y-2.5">
            {requests.slice(0, 5).map((req) => (
              <Link
                key={req.id}
                to={`/requests/${req.id}`}
                className="flex items-center justify-between rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border-subtle)] p-3 transition-colors hover:bg-[var(--doxa-surface-muted)]"
              >
                <div className="min-w-0 pr-3">
                  <p className="truncate text-sm font-semibold text-[var(--doxa-text-primary)]">
                    {req.title}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--doxa-text-muted)]">
                    {req.number_of_positions} position{req.number_of_positions > 1 ? 's' : ''}
                    {req.contract_type ? ` · ${req.contract_type}` : ''}
                  </p>
                </div>
                <RequestStatusBadge status={req.status} />
              </Link>
            ))}

            {!requestsQuery.isLoading && requests.length === 0 && (
              <div className="rounded-[var(--doxa-radius-md)] bg-[var(--doxa-surface-muted)] p-4 text-sm text-[var(--doxa-text-secondary)]">
                No recruitment requests yet. Create your first request to start the workflow.
              </div>
            )}
          </div>

          <div className="mt-4 border-t border-[var(--doxa-border-subtle)] pt-3">
            <Link
              to="/postings"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-text-secondary)] hover:text-[var(--doxa-text-primary)]"
            >
              <Scale className="h-3.5 w-3.5" />
              Manage AHP criteria weights on active postings
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}

export function DashboardPage() {
  const { user } = useAuth();

  if (user?.role === 'MANAGER') {
    return <ManagerDashboard />;
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[var(--doxa-text-primary)]">
          Welcome back{user ? `, ${user.first_name}` : ''}
        </h1>
        <p className="mt-1 text-sm text-[var(--doxa-text-secondary)]">
          Signed in as {user ? ROLE_LABELS[user.role] : 'User'} — DOXA Recruitment Workflow
        </p>
      </div>
    </div>
  );
}
