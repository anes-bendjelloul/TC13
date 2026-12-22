import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ArrowLeft, Plus, Send, Trash2, XCircle } from 'lucide-react';
import { requestsApi } from '@/features/manager/api/requestsApi';
import { ApiError } from '@/lib/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { RequestStatusBadge, SkillCategoryBadge } from '@/components/ui/Badge';

export function RequestDetailPage() {
  const { requestId } = useParams<{ requestId: string }>();
  const queryClient = useQueryClient();

  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillFamily, setNewSkillFamily] = useState('TECHNICAL');
  const [newSkillCategory, setNewSkillCategory] = useState('MUST_HAVE');
  const [isEditingSummary, setIsEditingSummary] = useState(false);
  const [editSummary, setEditSummary] = useState('');
  const [editResponsibilities, setEditResponsibilities] = useState('');
  const [feedbackError, setFeedbackError] = useState<string | null>(null);

  const requestQuery = useQuery({
    queryKey: ['request', requestId],
    queryFn: () => requestsApi.getRequest(requestId!),
    enabled: Boolean(requestId),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['request', requestId] });
    void queryClient.invalidateQueries({ queryKey: ['requests'] });
  };

  const submitMutation = useMutation({
    mutationFn: () => requestsApi.submitRequest(requestId!),
    onSuccess: invalidate,
    onError: (err) => setFeedbackError(err instanceof ApiError ? err.message : 'Submit failed.'),
  });

  const cancelMutation = useMutation({
    mutationFn: () => requestsApi.cancelRequest(requestId!),
    onSuccess: invalidate,
    onError: (err) => setFeedbackError(err instanceof ApiError ? err.message : 'Cancel failed.'),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      requestsApi.updateRequest(requestId!, {
        need_summary: editSummary,
        responsibilities: editResponsibilities,
      }),
    onSuccess: () => {
      setIsEditingSummary(false);
      invalidate();
    },
    onError: (err) => setFeedbackError(err instanceof ApiError ? err.message : 'Update failed.'),
  });

  const addSkillMutation = useMutation({
    mutationFn: () =>
      requestsApi.addSkill(requestId!, {
        name: newSkillName.trim(),
        family: newSkillFamily,
        category: newSkillCategory,
        needed_day_one: newSkillCategory === 'MUST_HAVE',
        learnable_after_hiring: newSkillCategory === 'LEARNABLE',
      }),
    onSuccess: () => {
      setNewSkillName('');
      invalidate();
    },
    onError: (err) => setFeedbackError(err instanceof ApiError ? err.message : 'Could not add skill.'),
  });

  const deleteSkillMutation = useMutation({
    mutationFn: (skillId: string) => requestsApi.deleteSkill(requestId!, skillId),
    onSuccess: invalidate,
  });

  if (requestQuery.isLoading) {
    return (
      <div className="mx-auto max-w-4xl">
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading request details...</p>
        </Card>
      </div>
    );
  }

  const req = requestQuery.data;
  if (!req) {
    return (
      <div className="mx-auto max-w-4xl">
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">Recruitment request not found.</p>
        </Card>
      </div>
    );
  }

  const isEditable = req.status === 'DRAFT' || req.status === 'NEEDS_CLARIFICATION';
  const isCancellable =
    req.status === 'DRAFT' || req.status === 'SUBMITTED' || req.status === 'NEEDS_CLARIFICATION';

  const startEditing = () => {
    setEditSummary(req.need_summary ?? '');
    setEditResponsibilities(req.responsibilities ?? '');
    setIsEditingSummary(true);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title={req.title}
        subtitle={`${req.number_of_positions} position${req.number_of_positions > 1 ? 's' : ''}${
          req.contract_type ? ` · ${req.contract_type}` : ''
        }${req.urgency ? ` · Urgency: ${req.urgency}` : ''}`}
        backLink={
          <Link
            to="/requests"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-text-secondary)] hover:text-[var(--doxa-text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to requests
          </Link>
        }
        actions={
          <div className="flex items-center gap-2.5">
            <RequestStatusBadge status={req.status} />
            {isEditable && (
              <Button
                size="sm"
                disabled={submitMutation.isPending}
                onClick={() => submitMutation.mutate()}
              >
                <Send className="h-3.5 w-3.5" />
                {req.status === 'NEEDS_CLARIFICATION' ? 'Resubmit to HR' : 'Submit to HR'}
              </Button>
            )}
            {isCancellable && (
              <Button
                size="sm"
                variant="danger"
                disabled={cancelMutation.isPending}
                onClick={() => cancelMutation.mutate()}
              >
                <XCircle className="h-3.5 w-3.5" />
                Cancel Request
              </Button>
            )}
          </div>
        }
      />

      {/* BR-03: NEEDS_CLARIFICATION is clearly distinct from REJECTED */}
      {req.status === 'NEEDS_CLARIFICATION' && (
        <div className="rounded-[var(--doxa-radius-lg)] border border-amber-300 bg-amber-50 p-5">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
            <div>
              <h2 className="text-sm font-bold text-amber-900">
                HR Requested Clarification (Not Rejected)
              </h2>
              <p className="mt-1 text-sm text-amber-800">
                {req.hr_comment || 'Please update the request details or skills and resubmit to HR.'}
              </p>
            </div>
          </div>
        </div>
      )}

      {req.status === 'REJECTED' && req.hr_comment && (
        <div className="rounded-[var(--doxa-radius-lg)] border border-red-200 bg-red-50 p-5">
          <h2 className="text-sm font-bold text-red-900">HR Rejection Reason</h2>
          <p className="mt-1 text-sm text-red-800">{req.hr_comment}</p>
        </div>
      )}

      {feedbackError && (
        <div className="rounded-[var(--doxa-radius-md)] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {feedbackError}
        </div>
      )}

      {/* Details Card */}
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
            Need & Responsibilities
          </h2>
          {isEditable && !isEditingSummary && (
            <Button variant="outline" size="sm" onClick={startEditing}>
              Edit Details
            </Button>
          )}
        </div>

        {isEditingSummary ? (
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-secondary)]">
                Need Summary
              </label>
              <textarea
                rows={2}
                value={editSummary}
                onChange={(e) => setEditSummary(e.target.value)}
                className="mt-1 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] p-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-secondary)]">
                Responsibilities
              </label>
              <textarea
                rows={3}
                value={editResponsibilities}
                onChange={(e) => setEditResponsibilities(e.target.value)}
                className="mt-1 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] p-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setIsEditingSummary(false)}>
                Cancel
              </Button>
              <Button
                size="sm"
                disabled={updateMutation.isPending}
                onClick={() => updateMutation.mutate()}
              >
                Save Changes
              </Button>
            </div>
          </div>
        ) : (
          <div className="grid gap-4 text-sm sm:grid-cols-2">
            <div className="sm:col-span-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                Need Summary
              </p>
              <p className="mt-1 whitespace-pre-line text-[var(--doxa-text-primary)]">
                {req.need_summary || '—'}
              </p>
            </div>
            <div className="sm:col-span-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                Responsibilities
              </p>
              <p className="mt-1 whitespace-pre-line text-[var(--doxa-text-primary)]">
                {req.responsibilities || '—'}
              </p>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                Experience Level
              </p>
              <p className="mt-1 text-[var(--doxa-text-primary)]">{req.experience_level || '—'}</p>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[var(--doxa-text-muted)]">
                Required Education
              </p>
              <p className="mt-1 text-[var(--doxa-text-primary)]">{req.required_education || '—'}</p>
            </div>
          </div>
        )}
      </Card>

      {/* Skills Card */}
      <Card className="space-y-4">
        <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
          Required Skills ({req.skills.length})
        </h2>

        {req.skills.length === 0 ? (
          <p className="text-sm text-[var(--doxa-text-secondary)]">No skills added yet.</p>
        ) : (
          <div className="divide-y divide-[var(--doxa-border-subtle)] rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border-subtle)]">
            {req.skills.map((skill) => (
              <div key={skill.id} className="flex items-center justify-between px-4 py-3">
                <div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-sm font-semibold text-[var(--doxa-text-primary)]">
                      {skill.name}
                    </span>
                    <SkillCategoryBadge category={skill.category} />
                  </div>
                  <p className="mt-0.5 text-xs text-[var(--doxa-text-muted)]">
                    Family: {skill.family}
                    {skill.needed_day_one ? ' · Needed day one' : ''}
                    {skill.learnable_after_hiring ? ' · Learnable after hiring' : ''}
                  </p>
                </div>
                {isEditable && (
                  <button
                    type="button"
                    onClick={() => deleteSkillMutation.mutate(skill.id)}
                    className="cursor-pointer rounded p-1.5 text-[var(--doxa-text-muted)] hover:bg-red-50 hover:text-[var(--doxa-error)]"
                    aria-label={`Delete ${skill.name}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {isEditable && (
          <div className="grid items-end gap-2.5 rounded-[var(--doxa-radius-md)] bg-[var(--doxa-surface-muted)] p-3 sm:grid-cols-12">
            <div className="sm:col-span-5">
              <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                Add Skill
              </label>
              <input
                type="text"
                placeholder="e.g. PostgreSQL"
                value={newSkillName}
                onChange={(e) => setNewSkillName(e.target.value)}
                className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2.5 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>
            <div className="sm:col-span-3">
              <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                Family
              </label>
              <select
                value={newSkillFamily}
                onChange={(e) => setNewSkillFamily(e.target.value)}
                className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2 text-sm outline-none"
              >
                <option value="TECHNICAL">Technical</option>
                <option value="BEHAVIORAL">Behavioral</option>
                <option value="DOMAIN">Domain</option>
                <option value="LANGUAGE">Language</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                Category
              </label>
              <select
                value={newSkillCategory}
                onChange={(e) => setNewSkillCategory(e.target.value)}
                className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2 text-sm outline-none"
              >
                <option value="MUST_HAVE">Must-have</option>
                <option value="LEARNABLE">Learnable</option>
                <option value="NICE_TO_HAVE">Nice-to-have</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <Button
                size="sm"
                className="w-full"
                disabled={!newSkillName.trim() || addSkillMutation.isPending}
                onClick={() => addSkillMutation.mutate()}
              >
                <Plus className="h-3.5 w-3.5" />
                Add
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
