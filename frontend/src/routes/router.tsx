import { Navigate, createBrowserRouter } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import { ProtectedRoute, PublicOnlyRoute, RoleGuard } from '@/components/routing/RouteGuards';
import { LoginPage } from '@/features/auth/LoginPage';
import { ModulePlaceholderPage } from '@/features/common/ModulePlaceholderPage';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { DecisionDetailPage } from '@/features/manager/decisions/DecisionDetailPage';
import { DecisionsListPage } from '@/features/manager/decisions/DecisionsListPage';
import { PostingAhpPage } from '@/features/manager/postings/PostingAhpPage';
import { PostingsListPage } from '@/features/manager/postings/PostingsListPage';
import { CreateRequestPage } from '@/features/manager/requests/CreateRequestPage';
import { RequestDetailPage } from '@/features/manager/requests/RequestDetailPage';
import { RequestsListPage } from '@/features/manager/requests/RequestsListPage';

export const router = createBrowserRouter([
  {
    element: <PublicOnlyRoute />,
    children: [
      {
        path: '/login',
        element: <LoginPage />,
      },
    ],
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          {
            path: '/',
            element: <Navigate to="/dashboard" replace />,
          },
          {
            element: <RoleGuard allowedRoles={['MANAGER', 'HR', 'RECRUITER']} />,
            children: [
              {
                path: '/dashboard',
                element: <DashboardPage />,
              },
              {
                path: '/requests',
                element: <RequestsListPage />,
              },
              {
                path: '/requests/new',
                element: <CreateRequestPage />,
              },
              {
                path: '/requests/:requestId',
                element: <RequestDetailPage />,
              },
              {
                path: '/postings',
                element: <PostingsListPage />,
              },
              {
                path: '/postings/:postingId',
                element: <PostingAhpPage />,
              },
              {
                path: '/decisions',
                element: <DecisionsListPage />,
              },
              {
                path: '/decisions/:decisionId',
                element: <DecisionDetailPage />,
              },
            ],
          },
          {
            element: <RoleGuard allowedRoles={['HR', 'RECRUITER']} />,
            children: [
              {
                path: '/candidates',
                element: (
                  <ModulePlaceholderPage
                    title="Candidates & Applications"
                    stepRange="Steps 5 & 6"
                    description="Manage candidate profiles, upload CVs, screen applications, and view advisory AI match scores."
                  />
                ),
              },
            ],
          },
          {
            element: (
              <RoleGuard
                allowedRoles={['HR', 'RECRUITER', 'INTERNAL_EVALUATOR', 'OPERATIONAL_EVALUATOR']}
              />
            ),
            children: [
              {
                path: '/interviews',
                element: (
                  <ModulePlaceholderPage
                    title="Interviews & Evaluations"
                    stepRange="Steps 7 & 8"
                    description="Schedule interviews, assign evaluators, manage reschedules, and submit criterion evaluations."
                  />
                ),
              },
            ],
          },
          {
            element: <RoleGuard allowedRoles={['HR']} />,
            children: [
              {
                path: '/admin',
                element: (
                  <ModulePlaceholderPage
                    title="HR Administration & Audit"
                    stepRange="Governance"
                    description="Manage internal user accounts, organizational structures, employees, and audit logs."
                  />
                ),
              },
            ],
          },
          {
            element: <RoleGuard allowedRoles={['CANDIDATE', 'EMPLOYEE']} />,
            children: [
              {
                path: '/portal',
                element: (
                  <ModulePlaceholderPage
                    title="Candidate Portal"
                    stepRange="Candidate Self-Service"
                    description="Track your applications, confirm proposed interview slots, or request a reschedule."
                  />
                ),
              },
            ],
          },
        ],
      },
    ],
  },
  {
    path: '*',
    element: <Navigate to="/login" replace />,
  },
]);
