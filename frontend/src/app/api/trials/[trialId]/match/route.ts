import { NextRequest, NextResponse } from "next/server";

const apiUrl = process.env.API_URL ?? "http://backend:8000";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ trialId: string }> },
) {
  const { trialId } = await context.params;
  const topN = request.nextUrl.searchParams.get("top_n") ?? "5";

  try {
    const response = await fetch(
      `${apiUrl}/api/trials/${encodeURIComponent(trialId)}/match?top_n=${topN}`,
      { cache: "no-store" },
    );
    const contentType = response.headers.get("content-type") ?? "";
    const payload = contentType.includes("application/json")
      ? await response.json()
      : { detail: await response.text() };

    return NextResponse.json(payload, { status: response.status });
  } catch {
    return NextResponse.json(
      { detail: "Matching API is unavailable." },
      { status: 503 },
    );
  }
}
