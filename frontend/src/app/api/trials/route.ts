import { NextResponse } from "next/server";

const apiUrl = process.env.API_URL ?? "http://backend:8000";

const fallbackTrials = [
  {
    nct_id: "NCT05081037",
    title: "Lifestyle Interventions to Prevent Postpartum Type II Diabetes Mellitus",
    condition: "Type 2 Diabetes Mellitus",
    min_age_years: 21,
    max_age_years: 45,
    gender_restriction: "FEMALE",
    healthy_volunteers_accepted: true,
  },
];

export async function GET() {
  try {
    const response = await fetch(`${apiUrl}/api/trials`, { cache: "no-store" });
    if (!response.ok) {
      return NextResponse.json(fallbackTrials);
    }

    return NextResponse.json(await response.json());
  } catch {
    return NextResponse.json(fallbackTrials);
  }
}
