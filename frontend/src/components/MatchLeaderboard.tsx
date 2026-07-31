"use client";

import { ChevronDown, ChevronRight, Loader2, ShieldCheck, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import type { TrialMatchResponse } from "@/types/trials";

type MatchLeaderboardProps = {
  matchResult: TrialMatchResponse | null;
  isLoading: boolean;
  error: string | null;
};

function probabilityStyle(score: number) {
  if (score >= 75) {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (score >= 50) {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  return "border-rose-200 bg-rose-50 text-rose-800";
}

function probabilityLabel(score: number) {
  if (score >= 75) {
    return "High Probability";
  }
  if (score >= 50) {
    return "Uncertain";
  }
  return "Low Probability";
}

export function MatchLeaderboard({
  matchResult,
  isLoading,
  error,
}: MatchLeaderboardProps) {
  const [expandedSubjectId, setExpandedSubjectId] = useState<number | null>(null);
  const rankedCandidates = useMemo(
    () =>
      [...(matchResult?.candidates ?? [])].sort(
        (a, b) => b.llm_analysis.eligibility_score - a.llm_analysis.eligibility_score,
      ),
    [matchResult],
  );

  if (isLoading) {
    return (
      <section className="flex h-full items-center justify-center bg-slate-50">
        <div className="rounded-lg border border-slate-200 bg-white px-6 py-5 text-center shadow-sm">
          <Loader2 className="mx-auto h-7 w-7 animate-spin text-teal-700" />
          <p className="mt-3 text-sm font-semibold text-slate-900">
            Running hybrid screening
          </p>
          <p className="mt-1 text-sm text-slate-500">
            Applying SQL filters, vector reranking, and explanation generation.
          </p>
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="flex h-full items-center justify-center bg-slate-50 p-8">
        <div className="max-w-xl rounded-lg border border-rose-200 bg-white p-6 text-rose-800">
          <div className="flex items-center gap-2 font-semibold">
            <TriangleAlert className="h-5 w-5" />
            Matching request failed
          </div>
          <p className="mt-2 text-sm text-rose-700">{error}</p>
        </div>
      </section>
    );
  }

  if (!matchResult) {
    return (
      <section className="flex h-full items-center justify-center bg-slate-50 p-8">
        <div className="max-w-xl rounded-lg border border-slate-200 bg-white p-6 text-center shadow-sm">
          <ShieldCheck className="mx-auto h-8 w-8 text-teal-700" />
          <h2 className="mt-3 text-lg font-bold text-slate-950">
            Select a trial to begin screening
          </h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            The leaderboard will show deterministic eligibility, semantic match
            strength, and the structured reasoning returned by the screening agent.
          </p>
        </div>
      </section>
    );
  }

  return (
    <section className="h-full overflow-y-auto bg-slate-50">
      <div className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase text-teal-700">
              Active Match Review
            </p>
            <h2 className="mt-1 text-xl font-bold text-slate-950">
              {matchResult.trial.nct_id}
            </h2>
            <p className="mt-1 max-w-4xl text-sm leading-6 text-slate-600">
              {matchResult.trial.title ?? "Untitled trial"}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-2 text-right text-sm">
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
              <p className="font-bold text-slate-950">
                {matchResult.deterministic_candidate_count}
              </p>
              <p className="text-xs text-slate-500">SQL-qualified</p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
              <p className="font-bold text-slate-950">
                {matchResult.llm_provider}
              </p>
              <p className="text-xs text-slate-500">LLM provider</p>
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-4 p-6">
        {rankedCandidates.map((candidate, index) => {
          const expanded = expandedSubjectId === candidate.subject_id;
          const score = candidate.llm_analysis.eligibility_score;

          return (
            <article
              className="rounded-lg border border-slate-200 bg-white shadow-sm"
              key={candidate.subject_id}
            >
              <button
                className="flex w-full items-center gap-4 p-4 text-left"
                onClick={() =>
                  setExpandedSubjectId(expanded ? null : candidate.subject_id)
                }
                type="button"
              >
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
                  #{index + 1}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      className="font-bold text-teal-800 underline-offset-4 hover:underline"
                      href={`/patients/${candidate.subject_id}`}
                      onClick={(event) => event.stopPropagation()}
                    >
                      Patient {candidate.subject_id}
                    </Link>
                    <span
                      className={`rounded-md border px-2 py-1 text-xs font-bold ${probabilityStyle(score)}`}
                    >
                      {probabilityLabel(score)}
                    </span>
                    <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-bold text-emerald-800">
                      SQL passed
                    </span>
                  </div>
                  <p className="mt-1 truncate text-sm text-slate-600">
                    {candidate.clinical_summary}
                  </p>
                </div>
                <div className="hidden text-right sm:block">
                  <p className="text-2xl font-bold text-slate-950">{score}</p>
                  <p className="text-xs text-slate-500">
                    Vector {candidate.vector_similarity.toFixed(3)}
                  </p>
                </div>
                {expanded ? (
                  <ChevronDown className="h-5 w-5 text-slate-400" />
                ) : (
                  <ChevronRight className="h-5 w-5 text-slate-400" />
                )}
              </button>

              {expanded && (
                <div className="border-t border-slate-200 p-4">
                  <div className="grid gap-4 xl:grid-cols-[1fr_1fr]">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                      <p className="text-sm font-bold text-slate-950">
                        Patient Clinical Summary
                      </p>
                      <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                        {candidate.clinical_summary}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                      <p className="text-sm font-bold text-slate-950">
                        Trial Eligibility Text
                      </p>
                      <p className="mt-2 max-h-72 overflow-y-auto whitespace-pre-wrap text-sm leading-6 text-slate-700">
                        {matchResult.trial.raw_eligibility_criteria ??
                          "No raw eligibility criteria available."}
                      </p>
                    </div>
                  </div>

                  <div className="mt-4 grid gap-4 lg:grid-cols-3">
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4">
                      <p className="font-bold text-emerald-900">Met Criteria</p>
                      <ul className="mt-2 space-y-2 text-sm text-emerald-900">
                        {candidate.llm_analysis.met_criteria.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                      <p className="font-bold text-amber-900">
                        Unmet/Exclusion Criteria
                      </p>
                      <ul className="mt-2 space-y-2 text-sm text-amber-900">
                        {candidate.llm_analysis.unmet_criteria.length === 0 ? (
                          <li>No explicit exclusions returned.</li>
                        ) : (
                          candidate.llm_analysis.unmet_criteria.map((item) => (
                            <li key={item}>{item}</li>
                          ))
                        )}
                      </ul>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-white p-4">
                      <p className="font-bold text-slate-950">
                        Justification Narrative
                      </p>
                      <p className="mt-2 text-sm leading-6 text-slate-700">
                        {candidate.llm_analysis.reasoning}
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
