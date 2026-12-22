import { useState } from 'react';
import type { FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { ApiError } from '@/lib/api/client';
import { getDefaultRouteForRole } from '@/lib/auth/permissions';
import { validateLoginForm } from './validation';
import type { LoginFormErrors } from './validation';

const STATS = [
  { value: '6', label: 'roles, one workflow' },
  { value: '5', label: 'weighted criteria' },
  { value: '100%', label: 'decisions traced' },
] as const;

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [keepSignedIn, setKeepSignedIn] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<LoginFormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fromPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);

    const errors = validateLoginForm({ email, password });
    setFieldErrors(errors);
    if (errors.email || errors.password) {
      return;
    }

    setIsSubmitting(true);
    try {
      const user = await login({ email: email.trim(), password }, keepSignedIn);
      const target = fromPath && fromPath !== '/login' ? fromPath : getDefaultRouteForRole(user.role);
      navigate(target, { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.code === 'ACCOUNT_DISABLED') {
          setServerError('Your account has been disabled. Contact your HR administrator.');
        } else if (error.code === 'INVALID_CREDENTIALS' || error.status === 401) {
          setServerError('Invalid email or password. Please check your credentials and try again.');
        } else {
          setServerError(error.message);
        }
      } else {
        setServerError('Unable to reach the DOXA server. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEmailChange = (value: string) => {
    setEmail(value);
    if (fieldErrors.email) {
      setFieldErrors((prev) => ({ ...prev, email: undefined }));
    }
    if (serverError) setServerError(null);
  };

  const handlePasswordChange = (value: string) => {
    setPassword(value);
    if (fieldErrors.password) {
      setFieldErrors((prev) => ({ ...prev, password: undefined }));
    }
    if (serverError) setServerError(null);
  };

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      {/* Left Brand Panel */}
      <section className="flex flex-col justify-between bg-[var(--doxa-obsidian)] px-8 py-8 lg:w-[44%] lg:px-14 lg:py-12">
        <div>
          <span className="text-[15px] font-extrabold tracking-[0.08em] text-[var(--doxa-lime)]">
            DOXA
          </span>
        </div>

        <div className="my-12 lg:my-0">
          <h1 className="max-w-[360px] text-[38px] font-bold leading-[1.06] tracking-[-0.025em] text-[var(--doxa-lime)] sm:text-[44px]">
            Recruit with evidence, decide as people.
          </h1>
          <p className="mt-5 max-w-[370px] text-[13.5px] leading-[1.55] text-[var(--doxa-text-on-dark-muted)]">
            Requests, criteria, candidates, interviews and decisions in one traceable workflow.
            AI suggests, your team decides.
          </p>

          <dl className="mt-9 grid max-w-[360px] grid-cols-3 gap-4">
            {STATS.map((stat) => (
              <div key={stat.label}>
                <dt className="text-[20px] font-bold leading-tight text-[var(--doxa-lime)]">
                  {stat.value}
                </dt>
                <dd className="mt-1 text-[11px] leading-[1.35] text-[var(--doxa-text-muted)]">
                  {stat.label}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* Right Sign-in Panel */}
      <main className="flex flex-1 items-center justify-center bg-[var(--doxa-canvas)] px-5 py-10 sm:px-8">
        <div className="w-full max-w-[420px] rounded-[var(--doxa-radius-xl)] bg-[var(--doxa-surface)] px-8 py-9 shadow-[var(--doxa-shadow-card)] sm:px-10 sm:py-10">
          <header>
            <h2 className="text-[26px] font-bold tracking-[-0.02em] text-[var(--doxa-text-primary)]">
              Sign in
            </h2>
            <p className="mt-1.5 text-[13px] leading-[1.45] text-[var(--doxa-text-secondary)]">
              Use the account your HR administrator created for you.
            </p>
          </header>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            {/* Work email */}
            <div>
              <label
                htmlFor="login-email"
                className="block text-[12.5px] font-semibold text-[#1e211c]"
              >
                Work email
              </label>
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="nadia.ouali@doxa.dz"
                value={email}
                onChange={(e) => handleEmailChange(e.target.value)}
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={fieldErrors.email ? 'login-email-error' : undefined}
                className={`mt-1.5 h-11 w-full rounded-[var(--doxa-radius-md)] border bg-white px-3.5 text-[14px] text-[var(--doxa-text-primary)] placeholder:text-[var(--doxa-text-muted)] outline-none transition-colors ${
                  fieldErrors.email
                    ? 'border-[var(--doxa-error)] focus:border-[var(--doxa-error)] focus:ring-1 focus:ring-[var(--doxa-error)]'
                    : 'border-[var(--doxa-border)] focus:border-[var(--doxa-focus-green)] focus:ring-1 focus:ring-[var(--doxa-focus-green)]'
                }`}
              />
              {fieldErrors.email && (
                <p
                  id="login-email-error"
                  role="alert"
                  className="mt-1.5 text-[11.5px] leading-[1.35] text-[var(--doxa-error)]"
                >
                  {fieldErrors.email}
                </p>
              )}
            </div>

            {/* Password */}
            <div>
              <label
                htmlFor="login-password"
                className="block text-[12.5px] font-semibold text-[#1e211c]"
              >
                Password
              </label>
              <input
                id="login-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => handlePasswordChange(e.target.value)}
                aria-invalid={Boolean(fieldErrors.password)}
                aria-describedby={fieldErrors.password ? 'login-password-error' : undefined}
                className={`mt-1.5 h-11 w-full rounded-[var(--doxa-radius-md)] border bg-white px-3.5 text-[14px] text-[var(--doxa-text-primary)] placeholder:text-[var(--doxa-text-muted)] outline-none transition-colors ${
                  fieldErrors.password
                    ? 'border-[var(--doxa-error)] focus:border-[var(--doxa-error)] focus:ring-1 focus:ring-[var(--doxa-error)]'
                    : showPassword
                      ? 'border-[var(--doxa-focus-green)] ring-1 ring-[var(--doxa-focus-green)]'
                      : 'border-[var(--doxa-border)] focus:border-[var(--doxa-focus-green)] focus:ring-1 focus:ring-[var(--doxa-focus-green)]'
                }`}
              />
              {fieldErrors.password && (
                <p
                  id="login-password-error"
                  role="alert"
                  className="mt-1.5 text-[11.5px] leading-[1.35] text-[var(--doxa-error)]"
                >
                  {fieldErrors.password}
                </p>
              )}
            </div>

            {/* Show password + Keep me signed in */}
            <div className="flex items-center justify-between pt-0.5 text-[12.5px] text-[#1e211c]">
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="inline-flex cursor-pointer items-center gap-1.5 font-medium text-[#1e211c] transition-opacity hover:opacity-75"
              >
                {showPassword ? (
                  <>
                    <EyeOff className="h-4 w-4 stroke-[1.75]" />
                    <span>Hide password</span>
                  </>
                ) : (
                  <>
                    <Eye className="h-4 w-4 stroke-[1.75]" />
                    <span>Show password</span>
                  </>
                )}
              </button>

              <label className="inline-flex cursor-pointer items-center gap-2 select-none font-medium text-[#1e211c]">
                <input
                  type="checkbox"
                  checked={keepSignedIn}
                  onChange={(e) => setKeepSignedIn(e.target.checked)}
                  className="h-4 w-4 cursor-pointer rounded border-[var(--doxa-border)] accent-[var(--doxa-focus-green)]"
                />
                <span>Keep me signed in</span>
              </label>
            </div>

            {serverError && (
              <div
                role="alert"
                className="rounded-[var(--doxa-radius-md)] border border-red-200 bg-[var(--doxa-error-soft)] px-3.5 py-2.5 text-[12.5px] text-[var(--doxa-error)]"
              >
                {serverError}
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="mt-2 h-11 w-full cursor-pointer rounded-[var(--doxa-radius-pill)] bg-[var(--doxa-lime)] text-[14px] font-semibold text-[var(--doxa-text-primary)] transition-colors hover:bg-[var(--doxa-lime-hover)] active:bg-[var(--doxa-lime-active)] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSubmitting ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <p className="mt-5 text-[11.5px] leading-[1.45] text-[var(--doxa-text-secondary)]">
            Accounts are created by HR. Contact your administrator if you can&apos;t access DOXA.
          </p>
        </div>
      </main>
    </div>
  );
}
