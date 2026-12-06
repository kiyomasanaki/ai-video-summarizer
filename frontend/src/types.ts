export type JobStatus = "queued" | "running" | "done" | "error";

export type LogLevel = "INFO" | "SUCCESS" | "ERROR" | "WARNING" | "PROCESSING";

export interface LogEntry {
  message: string;
  status: LogLevel;
  ts: string;
}

export interface JobResult {
  summary: string;
  transcript: string | null;
  title: string;
  history_id: string | null;
}

export interface Job {
  id: string;
  status: JobStatus;
  source_label: string;
  style: string;
  created_at: string;
  logs: LogEntry[];
  result: JobResult | null;
  error: string | null;
  error_code?: string | null;
}

export interface StyleOption {
  id: string;
  label: string;
}

export interface LanguageOption {
  code: string;
  label: string;
}

export interface Options {
  styles: StyleOption[];
  default_style: string;
  languages: LanguageOption[];
  default_language: string;
  max_upload_mb: number;
  upload_extensions: string[];
  // Plafonds d'usage (ajout du contrat) : daily_limit à 0 signifie illimité, auquel
  // cas quota_remaining vaut null.
  daily_limit: number;
  quota_remaining: number | null;
  max_duration_min: number;
}

export interface HistoryItem {
  id: string;
  title: string;
  source: string;
  created_at: string;
  preview: string;
}

export interface HistoryDetail {
  id: string;
  title: string;
  source: string;
  created_at: string;
  summary: string;
}

export type ProgressStep = 0 | 1 | 2 | 3 | 4;

export type Theme = "dark" | "light";
