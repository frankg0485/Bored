/**
 * Centralised config — all values read from EXPO_PUBLIC_* env vars.
 * To override locally create a .env.local (git-ignored).
 */
export const Config = {
  API_BASE: process.env.EXPO_PUBLIC_API_BASE ?? 'http://localhost:8000',
  USER_ID: process.env.EXPO_PUBLIC_USER_ID ?? 'u1',
} as const;
