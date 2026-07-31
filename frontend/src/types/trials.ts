export interface LLMAnalysis {
  eligibility_score: number;
  met_criteria: string[];
  unmet_criteria: string[];
  reasoning: string;
}

export interface TrialSummary {
  nct_id: string;
  title: string | null;
  condition: string | null;
  min_age_years: number | null;
  max_age_years: number | null;
  gender_restriction: "MALE" | "FEMALE" | "ALL" | string | null;
  healthy_volunteers_accepted: boolean | null;
}

export interface TrialMatchResult {
  rank: number;
  subject_id: number;
  deterministic_passed: boolean;
  vector_similarity: number;
  cosine_distance: number;
  clinical_summary: string;
  llm_analysis: LLMAnalysis;
}

export interface TrialMatchResponse {
  trial: TrialSummary & {
    raw_eligibility_criteria: string | null;
  };
  deterministic_candidate_count: number;
  returned_candidate_count: number;
  embedding_model: string;
  llm_provider: string;
  candidates: TrialMatchResult[];
}

export interface BackendCandidate {
  rank: number;
  subject_id: number;
  deterministic_eligibility_status: string;
  vector_similarity_score: number;
  cosine_distance: number;
  clinical_summary: string;
  llm_breakdown: LLMAnalysis;
}

export interface BackendMatchResponse {
  trial: TrialMatchResponse["trial"];
  deterministic_candidate_count: number;
  returned_candidate_count: number;
  embedding_model: string;
  llm_provider: string;
  candidates: BackendCandidate[];
}

export interface PatientDemographics {
  subject_id: string;
  gender: string | null;
  anchor_age: string | null;
  anchor_year: string | null;
  anchor_year_group: string | null;
  dod: string | null;
}

export interface PatientDiagnosis {
  hadm_id: string | null;
  seq_num: string | null;
  icd_code: string | null;
  icd_version: string | null;
  long_title: string | null;
}

export interface PatientLab {
  hadm_id: string | null;
  charttime: string | null;
  itemid: string | null;
  label: string | null;
  fluid: string | null;
  category: string | null;
  value: string | null;
  valuenum: string | null;
  valueuom: string | null;
  ref_range_lower: string | null;
  ref_range_upper: string | null;
  flag: string | null;
  priority: string | null;
  comments: string | null;
}

export interface PatientPrescription {
  hadm_id: string | null;
  starttime: string | null;
  stoptime: string | null;
  drug_type: string | null;
  drug: string | null;
  formulary_drug_cd: string | null;
  prod_strength: string | null;
  dose_val_rx: string | null;
  dose_unit_rx: string | null;
  form_val_disp: string | null;
  form_unit_disp: string | null;
  route: string | null;
}

export interface PatientDetailResponse {
  patient: PatientDemographics;
  clinical_summary: string | null;
  diagnoses: PatientDiagnosis[];
  labs: PatientLab[];
  prescriptions: PatientPrescription[];
  source_counts: {
    diagnoses: number;
    labs: number;
    prescriptions: number;
  };
  source_signals: {
    mentions_diabetes: boolean;
    mentions_insulin: boolean;
    mentions_glucose: boolean;
    has_abnormal_labs: boolean;
  };
}
