const TOKEN_KEY = 'doxa_access_token';

/**
 * Stores the JWT either in localStorage ("Keep me signed in") or sessionStorage.
 */
export const tokenStorage = {
  get(): string | null {
    return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY);
  },

  set(token: string, persist: boolean): void {
    this.clear();
    const storage = persist ? localStorage : sessionStorage;
    storage.setItem(TOKEN_KEY, token);
  },

  clear(): void {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
  },
};
