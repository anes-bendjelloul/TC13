import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Scale } from 'lucide-react';
import { postingsApi } from '@/features/manager/api/postingsApi';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { PostingStatusBadge } from '@/components/ui/Badge';
import { EmptyState } from '@/components/ui/EmptyState';

export function PostingsListPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['postings', { page: 1, size: 50 }],
    queryFn: () => postingsApi.listPostings({ page: 1, size: 50 }),
  });

  const postings = data?.items ?? [];

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader
        title="Job Postings & AHP Criteria"
        subtitle="Review job postings created from your approved requests and define pairwise AHP criteria weights."
      />

      {isLoading ? (
        <Card>
          <p className="text-sm text-[var(--doxa-text-secondary)]">Loading job postings...</p>
        </Card>
      ) : isError ? (
        <Card>
          <p className="text-sm text-[var(--doxa-error)]">
            Unable to load job postings. Please try again.
          </p>
        </Card>
      ) : postings.length === 0 ? (
        <EmptyState
          title="No job postings yet"
          description="Once HR approves your recruitment request and a recruiter drafts a posting, it will appear here for AHP weighting."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {postings.map((posting) => (
            <Card key={posting.id} className="flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
                      {posting.title}
                    </h2>
                    <p className="mt-1 text-xs text-[var(--doxa-text-muted)]">
                      Version {posting.version}
                      {posting.location ? ` · ${posting.location}` : ''}
                      {posting.contract_type ? ` · ${posting.contract_type}` : ''}
                    </p>
                  </div>
                  <PostingStatusBadge status={posting.status} />
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-[var(--doxa-border-subtle)] pt-3">
                <span className="text-xs text-[var(--doxa-text-secondary)]">
                  {posting.closing_date ? `Closes ${posting.closing_date}` : 'No closing date'}
                </span>
                <Link
                  to={`/postings/${posting.id}`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-focus-green)] hover:underline"
                >
                  <Scale className="h-3.5 w-3.5" />
                  Open & Weight Criteria
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
