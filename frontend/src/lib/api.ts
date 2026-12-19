import type { InfeasibilityDiagnostics } from '../types';

const RAW_API_BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1')
  .trim()
  .replace(/\/+$/, '');

const IS_ABSOLUTE_BASE =
  RAW_API_BASE.startsWith('http://') || RAW_API_BASE.startsWith('https://');

const API_V1_BASE = RAW_API_BASE.endsWith('/api/v1')
  ? RAW_API_BASE
  : IS_ABSOLUTE_BASE
    ? `${RAW_API_BASE}/api/v1`
    : RAW_API_BASE;

const API_ORIGIN = IS_ABSOLUTE_BASE ? RAW_API_BASE.replace(/\/api\/v1$/, '') : '';

export const SESSION_EXPIRED_EVENT = 'santastic:session-expired';

type TokenRefreshHandler = () => Promise<string | null>;
let tokenRefreshHandler: TokenRefreshHandler | null = null;

export function setTokenRefreshHandler(handler: TokenRefreshHandler | null): void {
  tokenRefreshHandler = handler;
}

export function resolveApiUrl(path: string): string {
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  if (path.startsWith('/api/')) {
    return `${API_ORIGIN}${path}`;
  }
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_V1_BASE}${cleanPath}`;
}

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;
  readonly diagnostics?: InfeasibilityDiagnostics;

  constructor(
    message: string,
    code = 'INTERNAL_ERROR',
    status = 500,
    diagnostics?: InfeasibilityDiagnostics
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.code = code;
    this.status = status;
    this.diagnostics = diagnostics;
  }
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    token?: string | null;
    body?: unknown;
    formData?: FormData;
    suppressSessionExpiredEvent?: boolean;
    _retriedAfterRefresh?: boolean;
  } = {}
): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.token) {
    headers['Authorization'] = `Bearer ${options.token}`;
  }
  let requestBody: BodyInit | undefined;
  if (options.formData) {
    requestBody = options.formData;
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    requestBody = JSON.stringify(options.body);
  }

  const targetUrl = resolveApiUrl(path);
  const resp = await fetch(targetUrl, {
    method: options.method || 'GET',
    headers,
    body: requestBody,
  });

  if (!resp.ok) {
    // Transparently refresh and retry once on 401 when a persistent refresh token is available
    if (
      resp.status === 401 &&
      options.token &&
      !options.suppressSessionExpiredEvent &&
      !options._retriedAfterRefresh &&
      tokenRefreshHandler
    ) {
      const refreshedToken = await tokenRefreshHandler();
      if (refreshedToken && refreshedToken !== options.token) {
        return apiRequest<T>(path, {
          ...options,
          token: refreshedToken,
          _retriedAfterRefresh: true,
        });
      }
    }

    let errPayload: {
      error?: {
        code?: string;
        message?: string;
        diagnostics?: InfeasibilityDiagnostics;
        fields?: Array<{ field: string; reason: string }>;
      };
    } = {};
    try {
      errPayload = await resp.json();
    } catch {
      // ignore non-json error bodies
    }
    const errObj = errPayload.error;
    if (
      resp.status === 401 &&
      options.token &&
      !options.suppressSessionExpiredEvent &&
      typeof window !== 'undefined'
    ) {
      window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
    }
    const fieldHint = errObj?.fields?.length
      ? ` (${errObj.fields.map((f) => `${f.field}: ${f.reason}`).join('; ')})`
      : '';
    throw new ApiClientError(
      (errObj?.message || `Request failed (${resp.status})`) + fieldHint,
      errObj?.code || 'INTERNAL_ERROR',
      resp.status,
      errObj?.diagnostics
    );
  }

  return (await resp.json()) as T;
}

export async function fetchPrivateImageObjectUrl(
  imageUrl: string,
  token: string
): Promise<string> {
  const url = resolveApiUrl(imageUrl);
  let resp = await fetch(url, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
  if (resp.status === 401 && tokenRefreshHandler) {
    const refreshedToken = await tokenRefreshHandler();
    if (refreshedToken && refreshedToken !== token) {
      resp = await fetch(url, {
        method: 'GET',
        headers: {
          Authorization: `Bearer ${refreshedToken}`,
        },
      });
    }
  }
  if (!resp.ok) {
    throw new Error('Private image unavailable');
  }
  const blob = await resp.blob();
  return URL.createObjectURL(blob);
}
