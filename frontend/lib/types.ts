export type Id = string | number;

export interface CvSummary {
  id: Id;
  candidate_id: Id;
  candidate_name?: string;
  filename: string;
  uploaded_at?: string;
}

export interface Candidate {
  id: Id;
  name: string;
  email?: string | null;
  location?: string | null;
  cv_count?: number;
  cvs?: CvSummary[];
}

export interface CvDetail extends CvSummary {
  extracted_text?: string | null;
  skills?: unknown[];
  education?: unknown[];
  experience?: unknown[];
}

export interface Requirement {
  id?: Id;
  skill: string;
  required: boolean;
  expected_level?: string | null;
}

export interface Offer {
  id: Id;
  title: string;
  location?: string | null;
  description?: string | null;
  requirements?: Requirement[];
}

export type AnalysisState = "pending" | "running" | "completed" | "error" | string;
export interface AnalysisItem {
  id: Id;
  cv_id: Id;
  candidate_id?: Id;
  candidate_name?: string;
  filename?: string;
  status: AnalysisState;
  error?: string | null;
  result_count?: number;
  results?: MatchResult[];
}

export interface AnalysisBatch {
  id: Id;
  offer_id: Id;
  status: AnalysisState;
  items: AnalysisItem[];
}

export type MatchStatus = "found" | "partial" | "not_found";
export interface MatchResult {
  result_id: Id;
  requirement_id: Id;
  skill: string;
  required: boolean;
  status: MatchStatus;
  method?: string | null;
  evidence?: string | null;
  explanation?: string | null;
  similarity?: number | null;
  review_status?: "CONFIRM" | "REMOVE" | "ADD" | null;
}

export interface ComparisonCv {
  cv_id: Id;
  candidate_id: Id;
  candidate_name: string;
  filename: string;
  item_id: Id;
  item_status: AnalysisState;
  results: MatchResult[];
}

export interface AnalysisResults {
  batch_id: Id;
  offer: { id: Id; title: string; company?: string | null };
  requirements: Requirement[];
  cvs: ComparisonCv[];
}

export interface Evaluation {
  annotations?: number;
  metrics?: { precision?: number | null; recall?: number | null; f1?: number | null } | null;
  annotation_count?: number | null;
  precision?: number | null;
  recall?: number | null;
  f1?: number | null;
  message?: string | null;
}
