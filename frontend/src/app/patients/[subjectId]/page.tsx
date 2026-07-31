"use client";

import {
  Activity,
  ArrowLeft,
  ClipboardList,
  FlaskConical,
  Pill,
  Stethoscope,
  UserRound,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import type {
  PatientDetailResponse,
  PatientDiagnosis,
  PatientLab,
  PatientPrescription,
} from "@/types/trials";

function valueOrDash(value: string | null | undefined) {
  return value && value.trim() ? value : "Not recorded";
}

function SignalBadge({
  active,
  label,
}: {
  active: boolean;
  label: string;
}) {
  return (
    <span
      className={`rounded-md border px-2.5 py-1 text-xs font-bold ${
        active
          ? "border-teal-200 bg-teal-50 text-teal-800"
          : "border-slate-200 bg-slate-50 text-slate-500"
      }`}
    >
      {label}
    </span>
  );
}

function Stat({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-4 py-3">
      <p className="text-xs font-bold uppercase text-slate-500">{label}</p>
      <p className="mt-1 text-lg font-bold text-slate-950">{value}</p>
    </div>
  );
}

function diagnosisText(diagnosis: PatientDiagnosis) {
  return diagnosis.long_title ?? diagnosis.icd_code ?? "Unlabeled diagnosis";
}

function prescriptionText(prescription: PatientPrescription) {
  const dose = [prescription.dose_val_rx, prescription.dose_unit_rx]
    .filter(Boolean)
    .join(" ");
  return [prescription.drug, prescription.prod_strength, dose, prescription.route]
    .filter(Boolean)
    .join(" | ");
}

function labText(lab: PatientLab) {
  const value = lab.valuenum ?? lab.value ?? "not recorded";
  const unit = lab.valueuom ? ` ${lab.valueuom}` : "";
  return `${lab.label ?? lab.itemid ?? "Lab"}: ${value}${unit}`;
}

export default function PatientDetailPage() {
  const params = useParams<{ subjectId: string }>();
  const subjectId = params.subjectId;
  const [patientDetail, setPatientDetail] = useState<PatientDetailResponse | null>(
    null,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadPatient() {
      setIsLoading(true);
      setError(null);

      try {
        const response = await fetch(`/api/patients/${subjectId}`, {
          cache: "no-store",
        });
        const payload = await response.json();

        if (!response.ok) {
          throw new Error(payload.detail ?? "Could not load patient detail.");
        }

        setPatientDetail(payload as PatientDetailResponse);
      } catch (requestError) {
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Could not load patient detail.",
        );
      } finally {
        setIsLoading(false);
      }
    }

    if (subjectId) {
      loadPatient();
    }
  }, [subjectId]);

  const abnormalLabs = useMemo(
    () => patientDetail?.labs.filter((lab) => lab.flag) ?? [],
    [patientDetail],
  );

  if (isLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-100 p-6 text-slate-950">
        <div className="rounded-lg border border-slate-200 bg-white px-6 py-5 shadow-sm">
          <Activity className="mx-auto h-7 w-7 animate-pulse text-teal-700" />
          <p className="mt-3 text-sm font-bold">Loading patient record</p>
        </div>
      </main>
    );
  }

  if (error || !patientDetail) {
    return (
      <main className="min-h-screen bg-slate-100 p-6 text-slate-950">
        <Link
          className="inline-flex items-center gap-2 text-sm font-bold text-teal-800 hover:underline"
          href="/"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to dashboard
        </Link>
        <div className="mt-6 rounded-lg border border-rose-200 bg-white p-6 text-rose-800">
          {error ?? "Patient record was not returned."}
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-100 text-slate-950">
      <header className="border-b border-slate-200 bg-white">
        <div className="px-5 py-4">
          <Link
            className="inline-flex items-center gap-2 text-sm font-bold text-teal-800 hover:underline"
            href="/"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to match dashboard
          </Link>
          <div className="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <div className="inline-flex items-center gap-2 rounded-md border border-teal-200 bg-teal-50 px-3 py-1 text-sm font-bold text-teal-800">
                <UserRound className="h-4 w-4" />
                Read-only MIMIC-IV Patient Review
              </div>
              <h1 className="mt-3 text-2xl font-bold">
                Patient {patientDetail.patient.subject_id}
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Source records used to build and audit the matching summary.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <SignalBadge
                active={patientDetail.source_signals.mentions_diabetes}
                label="Diabetes evidence"
              />
              <SignalBadge
                active={patientDetail.source_signals.mentions_insulin}
                label="Insulin evidence"
              />
              <SignalBadge
                active={patientDetail.source_signals.mentions_glucose}
                label="Glucose evidence"
              />
              <SignalBadge
                active={patientDetail.source_signals.has_abnormal_labs}
                label="Abnormal labs"
              />
            </div>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-5 px-5 py-5">
        <section className="grid gap-3 md:grid-cols-3 lg:grid-cols-6">
          <Stat label="Gender" value={valueOrDash(patientDetail.patient.gender)} />
          <Stat label="Age" value={valueOrDash(patientDetail.patient.anchor_age)} />
          <Stat
            label="Anchor Year"
            value={valueOrDash(patientDetail.patient.anchor_year)}
          />
          <Stat
            label="Year Group"
            value={valueOrDash(patientDetail.patient.anchor_year_group)}
          />
          <Stat
            label="Diagnoses"
            value={patientDetail.source_counts.diagnoses}
          />
          <Stat label="Labs" value={patientDetail.source_counts.labs} />
        </section>

        <section className="grid gap-5 xl:grid-cols-[1fr_1fr]">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
              <ClipboardList className="h-4 w-4 text-teal-700" />
              Generated Clinical Summary
            </div>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">
              {patientDetail.clinical_summary ??
                "No generated summary exists for this patient yet."}
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
              <Stethoscope className="h-4 w-4 text-teal-700" />
              Source Evidence Snapshot
            </div>
            <div className="mt-3 space-y-3 text-sm text-slate-700">
              <div>
                <p className="font-bold text-slate-950">Top diagnoses</p>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {patientDetail.diagnoses.slice(0, 6).map((diagnosis) => (
                    <li key={`${diagnosis.hadm_id}-${diagnosis.icd_code}`}>
                      {diagnosisText(diagnosis)}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-bold text-slate-950">Recent abnormal labs</p>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {abnormalLabs.length === 0 ? (
                    <li>No abnormal lab flags in returned records.</li>
                  ) : (
                    abnormalLabs.slice(0, 6).map((lab) => (
                      <li key={`${lab.charttime}-${lab.itemid}-${lab.value}`}>
                        {labText(lab)}
                      </li>
                    ))
                  )}
                </ul>
              </div>
              <div>
                <p className="font-bold text-slate-950">Recent medications</p>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {patientDetail.prescriptions.slice(0, 6).map((prescription) => (
                    <li key={`${prescription.starttime}-${prescription.drug}`}>
                      {prescriptionText(prescription) || "Medication not labeled"}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white">
          <div className="border-b border-slate-200 px-5 py-4">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
              <Stethoscope className="h-4 w-4 text-teal-700" />
              Diagnoses
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">HADM</th>
                  <th className="px-4 py-3">Seq</th>
                  <th className="px-4 py-3">ICD</th>
                  <th className="px-4 py-3">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patientDetail.diagnoses.map((diagnosis) => (
                  <tr key={`${diagnosis.hadm_id}-${diagnosis.seq_num}-${diagnosis.icd_code}`}>
                    <td className="px-4 py-3">{valueOrDash(diagnosis.hadm_id)}</td>
                    <td className="px-4 py-3">{valueOrDash(diagnosis.seq_num)}</td>
                    <td className="px-4 py-3 font-mono text-xs">
                      {valueOrDash(diagnosis.icd_code)}
                    </td>
                    <td className="px-4 py-3">{diagnosisText(diagnosis)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white">
          <div className="border-b border-slate-200 px-5 py-4">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
              <FlaskConical className="h-4 w-4 text-teal-700" />
              Recent Lab Events
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Chart Time</th>
                  <th className="px-4 py-3">Test</th>
                  <th className="px-4 py-3">Value</th>
                  <th className="px-4 py-3">Range</th>
                  <th className="px-4 py-3">Flag</th>
                  <th className="px-4 py-3">Category</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patientDetail.labs.map((lab) => (
                  <tr key={`${lab.charttime}-${lab.itemid}-${lab.value}-${lab.flag}`}>
                    <td className="px-4 py-3">{valueOrDash(lab.charttime)}</td>
                    <td className="px-4 py-3">{valueOrDash(lab.label ?? lab.itemid)}</td>
                    <td className="px-4 py-3">
                      {[lab.valuenum ?? lab.value, lab.valueuom]
                        .filter(Boolean)
                        .join(" ") || "Not recorded"}
                    </td>
                    <td className="px-4 py-3">
                      {[lab.ref_range_lower, lab.ref_range_upper]
                        .filter(Boolean)
                        .join(" - ") || "Not recorded"}
                    </td>
                    <td className="px-4 py-3">
                      {lab.flag ? (
                        <span className="rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-xs font-bold text-amber-800">
                          {lab.flag}
                        </span>
                      ) : (
                        "Not flagged"
                      )}
                    </td>
                    <td className="px-4 py-3">{valueOrDash(lab.category)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white">
          <div className="border-b border-slate-200 px-5 py-4">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-950">
              <Pill className="h-4 w-4 text-teal-700" />
              Prescriptions
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Start</th>
                  <th className="px-4 py-3">Stop</th>
                  <th className="px-4 py-3">Drug</th>
                  <th className="px-4 py-3">Strength</th>
                  <th className="px-4 py-3">Dose</th>
                  <th className="px-4 py-3">Route</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patientDetail.prescriptions.map((prescription) => (
                  <tr key={`${prescription.starttime}-${prescription.drug}-${prescription.route}`}>
                    <td className="px-4 py-3">{valueOrDash(prescription.starttime)}</td>
                    <td className="px-4 py-3">{valueOrDash(prescription.stoptime)}</td>
                    <td className="px-4 py-3 font-medium text-slate-950">
                      {valueOrDash(prescription.drug)}
                    </td>
                    <td className="px-4 py-3">
                      {valueOrDash(prescription.prod_strength)}
                    </td>
                    <td className="px-4 py-3">
                      {[prescription.dose_val_rx, prescription.dose_unit_rx]
                        .filter(Boolean)
                        .join(" ") || "Not recorded"}
                    </td>
                    <td className="px-4 py-3">{valueOrDash(prescription.route)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </main>
  );
}
