import { apiClient } from '@/lib/api/client';
import { endpoints } from '@/lib/api/endpoints';
import type { Page } from '@/types/api';
import type { AHPRead, PostingDetail, PostingRead } from '@/types/domain';
import type { JobPostingStatus } from '@/types/enums';

export interface AHPInputPayload {
  criteria_ids: string[];
  matrix: number[][];
}

export const postingsApi = {
  listPostings: (params?: { status?: JobPostingStatus | ''; search?: string; page?: number; size?: number }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set('status', params.status);
    if (params?.search) query.set('search', params.search);
    query.set('page', String(params?.page ?? 1));
    query.set('size', String(params?.size ?? 20));
    return apiClient.get<Page<PostingRead>>(`${endpoints.postings.list}?${query.toString()}`);
  },

  getPosting: (id: string) => apiClient.get<PostingDetail>(endpoints.postings.byId(id)),

  getAhp: (postingId: string) => apiClient.get<AHPRead>(endpoints.postings.ahp(postingId)),

  saveAhp: (postingId: string, payload: AHPInputPayload) =>
    apiClient.put<AHPRead>(endpoints.postings.ahp(postingId), payload),
};
