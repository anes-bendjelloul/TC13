import type { Role } from '@/types/enums';

export const ROLE_LABELS: Record<Role, string> = {
  MANAGER: 'Manager',
  HR: 'HR Director',
  RECRUITER: 'Internal Recruiter',
  INTERNAL_EVALUATOR: 'Internal Evaluator',
  OPERATIONAL_EVALUATOR: 'Operational Evaluator',
  CANDIDATE: 'Candidate',
  EMPLOYEE: 'Employee',
};

export function getDefaultRouteForRole(role: Role): string {
  switch (role) {
    case 'CANDIDATE':
    case 'EMPLOYEE':
      return '/portal';
    case 'INTERNAL_EVALUATOR':
    case 'OPERATIONAL_EVALUATOR':
      return '/interviews';
    case 'MANAGER':
    case 'HR':
    case 'RECRUITER':
    default:
      return '/dashboard';
  }
}

export function hasAnyRole(userRole: Role | undefined, allowedRoles?: Role[]): boolean {
  if (!allowedRoles || allowedRoles.length === 0) return true;
  if (!userRole) return false;
  return allowedRoles.includes(userRole);
}
