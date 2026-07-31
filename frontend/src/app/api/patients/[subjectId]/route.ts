import { NextResponse } from "next/server";

const apiUrl = process.env.API_URL ?? "http://backend:8000";

export async function GET(
  _request: Request,
  context: { params: Promise<{ subjectId: string }> },
) {
  const { subjectId } = await context.params;

  try {
    const response = await fetch(
      `${apiUrl}/api/patients/${encodeURIComponent(subjectId)}`,
      { cache: "no-store" },
    );
    const contentType = response.headers.get("content-type") ?? "";
    const payload = contentType.includes("application/json")
      ? await response.json()
      : { detail: await response.text() };

    return NextResponse.json(payload, { status: response.status });
  } catch {
    return NextResponse.json(
      { detail: "Patient API is unavailable." },
      { status: 503 },
    );
  }
}
