export type FactorRetry = {
  modality: "face" | "gesture";
  token: string;
  expiresAt: string;
};
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public retryAfterSeconds?: number,
    public factorRetry?: FactorRetry,
  ) {
    super(message);
  }
}
export async function api(
  path: string,
  options: RequestInit = {},
  enrollmentToken?: string,
) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const headers = new Headers(options.headers);
    if (options.body && !(options.body instanceof FormData))
      headers.set("Content-Type", "application/json");
    if (enrollmentToken) headers.set("X-Enrollment-Token", enrollmentToken);
    const response = await fetch("/api/v2" + path, {
      ...options,
      headers,
      credentials: "include",
      signal: controller.signal,
    });
    const body = await response.json();
    if (!response.ok)
      throw new ApiError(
        typeof body.detail === "string"
          ? body.detail
          : typeof body.detail?.message === "string"
            ? body.detail.message
            : "Request invalid. Check your inputs.",
        response.status,
        response.status === 429
          ? Number(
              body.detail?.retryAfterSeconds ??
                response.headers.get("Retry-After"),
            ) || undefined
          : undefined,
        body.detail?.retry,
      );
    return body;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new Error(
      error instanceof DOMException && error.name === "AbortError"
        ? "Request timed out. Start a fresh attempt."
        : "Backend unavailable. Check system health and retry.",
    );
  } finally {
    clearTimeout(timer);
  }
}
export type Challenge = {
  challengeId: string;
  nonce: string;
  phrase?: string;
  direction?: string;
  action?: string;
  expiresAt: string;
};
export type HandFrame = { t: number; points: number[][] };
