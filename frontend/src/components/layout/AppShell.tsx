import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  Calendar,
  ClipboardCheck,
  FileText,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { ROLE_LABELS, hasAnyRole } from '@/lib/auth/permissions';
import type { Role } from '@/types/enums';

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  roles?: Role[];
}

const NAV_ITEMS: NavItem[] = [
  {
    to: '/dashboard',
    label: 'Dashboard',
    icon: LayoutDashboard,
    roles: ['MANAGER', 'HR', 'RECRUITER'],
  },
  {
    to: '/requests',
    label: 'Requests',
    icon: FileText,
    roles: ['MANAGER', 'HR', 'RECRUITER'],
  },
  {
    to: '/postings',
    label: 'Job Postings',
    icon: Briefcase,
    roles: ['MANAGER', 'HR', 'RECRUITER'],
  },
  {
    to: '/candidates',
    label: 'Candidates',
    icon: Users,
    roles: ['HR', 'RECRUITER'],
  },
  {
    to: '/interviews',
    label: 'Interviews',
    icon: Calendar,
    roles: ['HR', 'RECRUITER', 'INTERNAL_EVALUATOR', 'OPERATIONAL_EVALUATOR'],
  },
  {
    to: '/decisions',
    label: 'Decisions',
    icon: ClipboardCheck,
    roles: ['MANAGER', 'HR', 'RECRUITER'],
  },
  {
    to: '/admin',
    label: 'Administration',
    icon: ShieldCheck,
    roles: ['HR'],
  },
  {
    to: '/portal',
    label: 'Candidate Portal',
    icon: Briefcase,
    roles: ['CANDIDATE', 'EMPLOYEE'],
  },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const visibleNav = NAV_ITEMS.filter((item) => hasAnyRole(user?.role, item.roles));

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="flex min-h-screen bg-[var(--doxa-canvas)] text-[var(--doxa-text-primary)]">
      <aside className="flex w-64 shrink-0 flex-col justify-between bg-[var(--doxa-obsidian)] px-5 py-6 text-white">
        <div>
          <div className="mb-8 px-2 text-base font-extrabold tracking-[0.14em] text-[var(--doxa-lime)]">
            DOXA
          </div>
          <nav className="space-y-1">
            {visibleNav.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-[var(--doxa-radius-md)] px-3 py-2.5 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-[var(--doxa-lime)] text-[var(--doxa-obsidian)]'
                        : 'text-[var(--doxa-text-on-dark-muted)] hover:bg-[var(--doxa-obsidian-elevated)] hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-white/10 pt-4">
          {user && (
            <div className="mb-3 px-2">
              <div className="truncate text-sm font-semibold text-white">
                {user.first_name} {user.last_name}
              </div>
              <div className="truncate text-xs text-[var(--doxa-text-muted)]">
                {ROLE_LABELS[user.role]}
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2.5 rounded-[var(--doxa-radius-md)] px-3 py-2 text-sm font-medium text-[var(--doxa-text-on-dark-muted)] transition-colors hover:bg-[var(--doxa-obsidian-elevated)] hover:text-white"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <main className="flex-1 p-8">
        <Outlet />
      </main>
    </div>
  );
}
