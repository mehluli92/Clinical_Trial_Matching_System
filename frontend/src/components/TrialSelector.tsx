"use client";

import { Database, Filter, Users } from "lucide-react";
import type { TrialSummary } from "@/types/trials";

type TrialSelectorProps = {
  trials: TrialSummary[];
  selectedTrialId: string | null;
  isLoading: boolean;
  onSelectTrial: (trial: TrialSummary) => void;
};

function ageLabel(trial: TrialSummary) {
  if (trial.min_age_years && trial.max_age_years) {
    return `Age ${trial.min_age_years}-${trial.max_age_years}`;
  }
  if (trial.min_age_years) {
    return `Age ${trial.min_age_years}+`;
  }
  if (trial.max_age_years) {
    return `Age <= ${trial.max_age_years}`;
  }
  return "Age unrestricted";
}

export function TrialSelector({
  trials,
  selectedTrialId,
  isLoading,
  onSelectTrial,
}: TrialSelectorProps) {
  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-slate-200 bg-white">
      <div className="border-b border-slate-200 px-5 py-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Database className="h-4 w-4 text-teal-700" />
          Ingested Trials
        </div>
        <p className="mt-1 text-sm text-slate-500">
          Coordinator view of structured protocol constraints.
        </p>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {isLoading ? (
          <div className="space-y-3">
            {[0, 1, 2].map((item) => (
              <div
                className="h-28 animate-pulse rounded-lg border border-slate-200 bg-slate-100"
                key={item}
              />
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {trials.map((trial) => {
              const selected = selectedTrialId === trial.nct_id;

              return (
                <button
                  className={`w-full rounded-lg border p-4 text-left transition ${
                    selected
                      ? "border-teal-700 bg-teal-50 shadow-sm"
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                  key={trial.nct_id}
                  onClick={() => onSelectTrial(trial)}
                  type="button"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-bold text-slate-950">
                        {trial.nct_id}
                      </p>
                      <p className="mt-1 line-clamp-2 text-sm font-medium leading-5 text-slate-700">
                        {trial.title ?? "Untitled trial"}
                      </p>
                    </div>
                    <span className="rounded-md bg-slate-900 px-2 py-1 text-xs font-semibold text-white">
                      SQL
                    </span>
                  </div>

                  <p className="mt-3 text-sm text-slate-600">
                    {trial.condition ?? "Condition not specified"}
                  </p>

                  <div className="mt-3 flex flex-wrap gap-2">
                    <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-slate-700">
                      <Filter className="h-3 w-3" />
                      {ageLabel(trial)}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-slate-700">
                      <Users className="h-3 w-3" />
                      Sex: {trial.gender_restriction ?? "ALL"}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </aside>
  );
}
