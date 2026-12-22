import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { getDefaultRouteForRole, hasAnyRole } from '@/lib/auth/permissions';
import type { Role } from '@/types/enums';

function FullscreenLoader() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--doxa-canvas)]">
      <div className="flex flex-col items-center gap-3">
        <span className="text-sm font-bold tracking-[0.14em] text-[var(--doxa-obsidian)]">
          DOXA
        </span>
        <span className="text-xs text-[var(--doxa-text-secondary)]">
          Loading workspace...
        </span>
      </div>
    </div>
  );
}

export function ProtectedRoute() {
  const { isAuthenticated, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return <FullscreenLoader />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}

export function PublicOnlyRoute() {
  const { isAuthenticated, isInitializing, user } = useAuth();

  if (isInitializing) {
    return <FullscreenLoader />;
  }

  if (isAuthenticated && user) {
    return <Navigate to={getDefaultRouteForRole(user.role)} replace />;
  }

  return <Outlet />;
}

export function RoleGuard({ allowedRoles }: { allowedRoles: Role[] }) {
  const { user } = useAuth();

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!hasAnyRole(user.role, allowedRoles)) {
    return <Navigate to={getDefaultRouteForRole(user.role)} replace />;
  }

  return <Outlet />;
}
