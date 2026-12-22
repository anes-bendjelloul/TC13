export const API_V1 = '/api/v1';

export const endpoints = {
  health: '/health',
  auth: {
    login: `${API_V1}/auth/login`,
    me: `${API_V1}/auth/me`,
    changePassword: `${API_V1}/auth/change-password`,
  },
  users: {
    list: `${API_V1}/users`,
    byId: (id: string) => `${API_V1}/users/${id}`,
    resetPassword: (id: string) => `${API_V1}/users/${id}/reset-password`,
  },
  structures: {
    list: `${API_V1}/structures`,
    byId: (id: string) => `${API_V1}/structures/${id}`,
  },
  requests: {
    list: `${API_V1}/recruitment-requests`,
    byId: (id: string) => `${API_V1}/recruitment-requests/${id}`,
    submit: (id: string) => `${API_V1}/recruitment-requests/${id}/submit`,
    cancel: (id: string) => `${API_V1}/recruitment-requests/${id}/cancel`,
    review: (id: string) => `${API_V1}/recruitment-requests/${id}/review`,
    skills: (id: string) => `${API_V1}/recruitment-requests/${id}/skills`,
  },
  postings: {
    list: `${API_V1}/job-postings`,
    byId: (id: string) => `${API_V1}/job-postings/${id}`,
    submit: (id: string) => `${API_V1}/job-postings/${id}/submit`,
    review: (id: string) => `${API_V1}/job-postings/${id}/review`,
    close: (id: string) => `${API_V1}/job-postings/${id}/close`,
    cancel: (id: string) => `${API_V1}/job-postings/${id}/cancel`,
    criteria: (id: string) => `${API_V1}/job-postings/${id}/criteria`,
    ahp: (id: string) => `${API_V1}/job-postings/${id}/ahp`,
    matchRanking: (id: string) => `${API_V1}/job-postings/${id}/match-ranking`,
  },
  candidates: {
    list: `${API_V1}/candidates`,
    me: `${API_V1}/candidates/me`,
    byId: (id: string) => `${API_V1}/candidates/${id}`,
  },
  documents: {
    list: `${API_V1}/documents`,
    byId: (id: string) => `${API_V1}/documents/${id}`,
    download: (id: string) => `${API_V1}/documents/${id}/download`,
  },
  applications: {
    list: `${API_V1}/applications`,
    byId: (id: string) => `${API_V1}/applications/${id}`,
    screen: (id: string) => `${API_V1}/applications/${id}/screen`,
    forwardToHr: (id: string) => `${API_V1}/applications/${id}/forward-to-hr`,
    synthesis: (id: string) => `${API_V1}/applications/${id}/synthesis`,
    decisions: (id: string) => `${API_V1}/applications/${id}/decisions`,
  },
  interviews: {
    list: `${API_V1}/interviews`,
    byId: (id: string) => `${API_V1}/interviews/${id}`,
    confirm: (id: string) => `${API_V1}/interviews/${id}/confirm`,
    requestReschedule: (id: string) => `${API_V1}/interviews/${id}/request-reschedule`,
    complete: (id: string) => `${API_V1}/interviews/${id}/complete`,
    cancel: (id: string) => `${API_V1}/interviews/${id}/cancel`,
  },
  decisions: {
    list: `${API_V1}/decisions`,
    byId: (id: string) => `${API_V1}/decisions/${id}`,
    approve: (id: string) => `${API_V1}/decisions/${id}/approve`,
  },
  employees: {
    list: `${API_V1}/employees`,
    me: `${API_V1}/employees/me`,
    byId: (id: string) => `${API_V1}/employees/${id}`,
  },
  auditLogs: `${API_V1}/audit-logs`,
} as const;
