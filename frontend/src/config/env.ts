/**
 * Typed runtime environment configuration.
 * In development, VITE_API_BASE_URL can remain empty so requests go through Vite's `/api` proxy.
 */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ?? '',
} as const;
