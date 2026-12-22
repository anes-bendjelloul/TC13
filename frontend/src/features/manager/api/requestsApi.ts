import { apiClient } from '@/lib/api/client';
import { endpoints } from '@/lib/api/endpoints';
import type { Page } from '@/types/api';
import type { RequestDetail, RequestRead, SkillRead, StructureRead } from '@/types/domain';
import type { RequestStatus, SkillCategory, SkillFamily } from '@/types/enums';

export interface SkillCreatePayload {
  name: string;
  family: SkillFamily;
  category: SkillCategory;
  required_level?: string | null;
  needed_day_one?: boolean;
  learnable_after_hiring?: boolean;
  learning_time?: string | null;
  internal_training?: boolean;
  justification?: string | null;
}

export interface RequestCreatePayload {
  structure_id: string;
  title: string;
  number_of_positions: number;
  reason?: string | null;
  contract_type?: string | null;
  desired_start_date?: string | null;
  urgency?: string | null;
  need_summary?: string | null;
  responsibilities?: string | null;
  missions?: string[] | null;
  experience_level?: string | null;
  required_education?: string | null;
  team_context?: string | null;
  constraints?: string | null;
  skills?: SkillCreatePayload[];
}

export type RequestUpdatePayload = Partial<Omit<RequestCreatePayload, 'skills'>>;

export const requestsApi = {
  listStructures: () =>
    apiClient.get<Page<StructureRead>>(`${endpoints.structures.list}?page=1&size=100`),

  listRequests: (params?: { status?: RequestStatus | ''; page?: number; size?: number }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set('status', params.status);
    query.set('page', String(params?.page ?? 1));
    query.set('size', String(params?.size ?? 20));
    return apiClient.get<Page<RequestRead>>(`${endpoints.requests.list}?${query.toString()}`);
  },

  getRequest: (id: string) => apiClient.get<RequestDetail>(endpoints.requests.byId(id)),

  createRequest: (payload: RequestCreatePayload) =>
    apiClient.post<RequestDetail>(endpoints.requests.list, payload),

  updateRequest: (id: string, payload: RequestUpdatePayload) =>
    apiClient.patch<RequestDetail>(endpoints.requests.byId(id), payload),

  submitRequest: (id: string) =>
    apiClient.post<RequestDetail>(endpoints.requests.submit(id)),

  cancelRequest: (id: string) =>
    apiClient.post<RequestDetail>(endpoints.requests.cancel(id)),

  addSkill: (requestId: string, payload: SkillCreatePayload) =>
    apiClient.post<SkillRead>(endpoints.requests.skills(requestId), payload),

  deleteSkill: (requestId: string, skillId: string) =>
    apiClient.delete<void>(`${endpoints.requests.skills(requestId)}/${skillId}`),
};
