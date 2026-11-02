export class ApiError extends Error {
  constructor(
    public status: number,
    public errorCode: string,
    message: string,
    public detail?: string
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

let csrfTokenCache: string | null = null;

export function setCsrfToken(token: string | null) {
  csrfTokenCache = token;
  if (token) {
    localStorage.setItem('order_care_csrf_token', token);
  } else {
    localStorage.removeItem('order_care_csrf_token');
  }
}

export function getCsrfToken(): string | null {
  if (!csrfTokenCache) {
    csrfTokenCache = localStorage.getItem('order_care_csrf_token');
  }
  return csrfTokenCache;
}

export async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});

  if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }

  const csrf = getCsrfToken();
  if (csrf && options.method && !['GET', 'HEAD', 'OPTIONS'].includes(options.method.toUpperCase())) {
    headers.set('X-CSRF-Token', csrf);
  }

  // Generate unique trace ID for each client call
  if (!headers.has('X-Trace-Id')) {
    headers.set('X-Trace-Id', `trc_ui_${Math.random().toString(36).substring(2, 10)}`);
  }

  const response = await fetch(endpoint, {
    ...options,
    headers,
    credentials: 'include',
  });

  const csrfResponse = response.headers.get('X-CSRF-Token');
  if (csrfResponse) {
    setCsrfToken(csrfResponse);
  }

  if (!response.ok) {
    let errorCode = `HTTP_${response.status}`;
    let message = response.statusText;
    let detail = '';

    try {
      const errorJson = await response.json();
      errorCode = errorJson.error_code || errorCode;
      message = errorJson.message || errorJson.detail || message;
      detail = errorJson.detail || '';
    } catch {
      // Use fallback
    }

    throw new ApiError(response.status, errorCode, message, detail);
  }

  return response.json();
}
