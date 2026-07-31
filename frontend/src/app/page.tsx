"use client";

import { Activity, ShieldCheck, UserRoundCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { MatchLeaderboard } from "@/components/MatchLeaderboard";
import { TrialSelector } from "@/components/TrialSelector";
import type {
  BackendMatchResponse,
  TrialMatchResponse,
  TrialSummary,
} from "@/types/trials";

function normalizeMatchResponse(payload: BackendMatchResponse): TrialMatchResponse {
  return {
    trial: payload.trial,
    deterministic_candidate_count: payload.deterministic_candidate_count,
    returned_candidate_count: payload.returned_candidate_count,
    embedding_model: payload.embedding_model,
    llm_provider: payload.llm_provider,
    candidates: payload.candidates.map((candidate) => ({
      rank: candidate.rank,
      subject_id: candidate.subject_id,
      deterministic_passed:
        candidate.deterministic_eligibility_status.toLowerCase() === "passed",
      vector_similarity: candidate.vector_similarity_score,
      cosine_distance: candidate.cosine_distance,
      clinical_summary: candidate.clinical_summary,
      llm_analysis: candidate.llm_breakdown,
    })),
  };
}

export default function CoordinatorDashboard() {
  const [trials, setTrials] = useState<TrialSummary[]>([]);
  const [selectedTrial, setSelectedTrial] = useState<TrialSummary | null>(null);
  const [matchResult, setMatchResult] = useState<TrialMatchResponse | null>(null);
  const [isLoadingTrials, setIsLoadingTrials] = useState(true);
  const [isMatching, setIsMatching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadTrials() {
      setIsLoadingTrials(true);
      try {
        const response = await fetch("/api/trials", { cache: "no-store" });
        const payload = (await response.json()) as TrialSummary[];
        setTrials(payload);
      } catch {
        setError("Could not load trial protocols.");
      } finally {
        setIsLoadingTrials(false);
      }
    }

    loadTrials();
  }, []);

  async function handleSelectTrial(trial: TrialSummary) {
    setSelectedTrial(trial);
    setMatchResult(null);
    setError(null);
    setIsMatching(true);

    try {
      const response = await fetch(
        `/api/trials/${encodeURIComponent(trial.nct_id)}/match?top_n=5`,
        { cache: "no-store" },
      );
      const payload = await response.json();

      if (!response.ok) {
        throw new Error(payload.detail ?? "Matching request failed.");
      }

      setMatchResult(normalizeMatchResponse(payload as BackendMatchResponse));
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Matching request failed.",
      );
    } finally {
      setIsMatching(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-100 text-slate-950">
      <header className="border-b border-slate-200 bg-white">
        <div className="flex flex-col gap-4 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-md border border-teal-200 bg-teal-50 px-3 py-1 text-sm font-bold text-teal-800">
              <ShieldCheck className="h-4 w-4" />
              Clinical Trial Matcher Portal // Coordinator Session
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-950">
              Patient-to-Trial Screening Dashboard
            </h1>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-600">
              You are viewing the coordinator audit workspace: protocol constraints,
              SQL qualification, semantic ranking, and generated eligibility reasoning.
            </p>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
                <UserRoundCheck className="h-4 w-4 text-teal-700" />
                Coordinator
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Reviews ranked candidates before outreach.
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
                <Activity className="h-4 w-4 text-teal-700" />
                Live API
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Reads trial matches from FastAPI.
              </p>
            </div>
          </div>
        </div>
      </header>

      <div className="grid h-[calc(100vh-169px)] min-h-[720px] grid-cols-1 overflow-hidden lg:grid-cols-[390px_1fr]">
        <TrialSelector
          isLoading={isLoadingTrials}
          onSelectTrial={handleSelectTrial}
          selectedTrialId={selectedTrial?.nct_id ?? null}
          trials={trials}
        />
        <MatchLeaderboard
          error={error}
          isLoading={isMatching}
          matchResult={matchResult}
        />
      </div>
    </main>
  );
}
