export type BackendHealth = {
  status: string;
  service?: string;
};

export type MatchingStatus = {
  status: string;
  next_step: string;
};

const apiUrl =
  process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function fetchBackendHealth(): Promise<BackendHealth | null> {
  try {
    const response = await fetch(`${apiUrl}/health`, { cache: "no-store" });
    if (!response.ok) {
      return null;
    }

    return response.json();
  } catch {
    return null;
  }
}

export async function fetchMatchingStatus(): Promise<MatchingStatus | null> {
  try {
    const response = await fetch(`${apiUrl}/matching/status`, { cache: "no-store" });
    if (!response.ok) {
      return null;
    }

    return response.json();
  } catch {
    return null;
  }
}
