const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const sessionStorageKey = "chat_session_initialized";
const accessTokenStorageKey = "chat_access_token";

export class UnauthorizedError extends Error {
  constructor() {
    super("Unauthorized");
    this.name = "UnauthorizedError";
  }
}

const normalizePath = (path: string) =>
  path.startsWith("/") ? path : `/${path}`;

export const buildApiUrl = (path: string): string => {
  const normalizedPath = normalizePath(path);
  if (!baseUrl) {
    return normalizedPath;
  }

  return `${baseUrl.replace(/\/$/, "")}${normalizedPath}`;
};

const getAuthHeaders = (token: string, headers?: HeadersInit): Headers => {
  const nextHeaders = new Headers(headers ?? {});
  nextHeaders.set("Authorization", `Bearer ${token}`);
  return nextHeaders;
};

async function requestWithSessionRetry(
  path: string,
  token: string,
  init: RequestInit = {},
  hasRetried = false,
): Promise<Response> {
  const response = await fetch(buildApiUrl(path), {
    ...init,
    credentials: "include",
    headers: getAuthHeaders(token, init.headers),
  });

  if (response.status !== 401 || hasRetried) {
    return response;
  }

  const sessionResponse = await fetch(buildApiUrl("/sessions"), {
    method: "POST",
    credentials: "include",
    headers: getAuthHeaders(token),
  });

  if (!sessionResponse.ok) {
    return response;
  }

  if (typeof window !== "undefined") {
    window.localStorage.setItem(sessionStorageKey, "true");
  }

  return requestWithSessionRetry(path, token, init, true);
}

export async function login(username: string, password: string): Promise<string> {
  const body = new URLSearchParams({ username, password });

  const response = await fetch(buildApiUrl("/login"), {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body,
  });

  if (!response.ok) {
    throw new Error("Invalid username or password");
  }

  const data = (await response.json()) as { access_token: string };
  return data.access_token;
}

export function storeAccessToken(token: string): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(accessTokenStorageKey, token);
}

export function getStoredAccessToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage.getItem(accessTokenStorageKey);
}

export function clearChatAuth(): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(accessTokenStorageKey);
  window.localStorage.removeItem(sessionStorageKey);
}

export async function ensureSessionIfNeeded(token: string): Promise<void> {
  if (typeof window === "undefined") {
    return;
  }

  if (window.localStorage.getItem(sessionStorageKey) === "true") {
    return;
  }

  const response = await fetch(buildApiUrl("/sessions"), {
    method: "POST",
    credentials: "include",
    headers: getAuthHeaders(token),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error("Failed to create session");
  }

  window.localStorage.setItem(sessionStorageKey, "true");
}

export async function createNewSession(token: string): Promise<void> {
  const response = await fetch(buildApiUrl("/sessions"), {
    method: "POST",
    credentials: "include",
    headers: getAuthHeaders(token),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to create session (${response.status})`);
  }

  if (typeof window !== "undefined") {
    window.localStorage.setItem(sessionStorageKey, "true");
  }
}

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  created_at?: string | null;
  sources?: ChatSource[];
  fallback_type?: string;
};

export type ChatSource = {
  source_file: string;
  section_title: string;
  score: number;
};

export type SessionHistoryItem = {
  session_id: string;
  created_at: string | null;
  first_message: string | null;
};

export async function fetchMessages(token: string): Promise<ChatMessage[]> {
  const response = await requestWithSessionRetry("/sessions/me/messages", token, {
    method: "GET",
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to load messages (${response.status})`);
  }

  return response.json();
}

export async function sendMessage(
  token: string,
  message: string,
): Promise<{ reply: string; sources: ChatSource[]; fallback_type?: string }> {
  const response = await requestWithSessionRetry("/chat", token, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message }),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to send message (${response.status})`);
  }

  const data = (await response.json()) as {
    reply: string;
    sources?: ChatSource[];
    fallback_type?: string;
  };
  return {
    reply: data.reply,
    sources: data.sources ?? [],
    fallback_type: data.fallback_type,
  };
}

export async function fetchSessionHistory(token: string): Promise<SessionHistoryItem[]> {
  const response = await fetch(buildApiUrl("/sessions/me"), {
    method: "GET",
    credentials: "include",
    headers: getAuthHeaders(token),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to load session history (${response.status})`);
  }

  return response.json();
}

export async function selectSession(token: string, sessionId: string): Promise<void> {
  const response = await fetch(buildApiUrl("/sessions/me/select"), {
    method: "POST",
    credentials: "include",
    headers: getAuthHeaders(token, {
      "Content-Type": "application/json",
    }),
    body: JSON.stringify({ session_id: sessionId }),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to select session (${response.status})`);
  }

  if (typeof window !== "undefined") {
    window.localStorage.setItem(sessionStorageKey, "true");
  }
}

export async function deleteSession(token: string, sessionId: string): Promise<void> {
  const response = await fetch(buildApiUrl(`/sessions/${sessionId}`), {
    method: "DELETE",
    credentials: "include",
    headers: getAuthHeaders(token),
  });

  if (response.status === 401) {
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    throw new Error(`Failed to delete session (${response.status})`);
  }
}
