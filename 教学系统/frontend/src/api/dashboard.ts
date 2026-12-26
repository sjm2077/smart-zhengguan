import api from "./index";

export interface KpiSummary {
  total_students: number;
  total_courses: number;
  avg_score: number;
  exam_pass_rate: number;
}

/** GET /api/dashboard/summary/ */
export function getDashboardSummary(params?: {
  semester_id?: number;
  college_id?: number;
}): Promise<KpiSummary> {
  return api.get("/dashboard/summary/", { params });
}

// ----------------------------------------------------------------
// Semester / College 基础数据 (用于筛选器)
// ----------------------------------------------------------------
export interface SemesterItem {
  id: number;
  name: string;
}

export interface CollegeItem {
  id: number;
  name: string;
}

// 兼容直接返回的数组和 DRF 按页返回的字典数据，保留学期的 is_current 等字段。
async function loadOptions<T>(url: string): Promise<T[]> {
  const rows: T[] = [];
  for (let page = 1; ; page++) {
    const data = await api.get<unknown, T[] | { results: T[]; next: string | null }>(
      url, { params: { page } },
    );
    if (Array.isArray(data)) return rows.concat(data);
    if (!Array.isArray(data?.results)) throw new Error("基础数据格式异常");
    rows.push(...data.results);
    if (!data.next || !data.results.length) return rows;
  }
}

export function getSemesters(): Promise<SemesterItem[]> {
  return loadOptions<SemesterItem>("/dashboard/semesters/");
}

export function getColleges(): Promise<CollegeItem[]> {
  return loadOptions<CollegeItem>("/dashboard/colleges/");
}

export interface GraduateEmploymentItem {
  name: string;
  value: number;
}

export interface GraduateEmploymentResponse {
  year: number | null;
  total: number;
  data: GraduateEmploymentItem[];
}

export interface DashboardAlertItem {
  id: string;
  level: "red" | "orange" | "yellow";
  levelLabel: string;
  title: string;
  desc: string;
}

export interface DashboardLiveItem {
  id: number;
  time: string;
  text: string;
  module?: string;
  action?: string;
  actor?: string;
}

/** GET /api/dashboard/graduate-employment/ */
export function getGraduateEmploymentStats(params?: {
  year?: number;
  college_id?: number;
}): Promise<GraduateEmploymentResponse> {
  return api.get("/dashboard/graduate-employment/", { params }) as unknown as Promise<GraduateEmploymentResponse>;
}

export interface SaveGraduateEmploymentPayload {
  year: number;
  college_id: number;
  destination_type:
    | 'employment'
    | 'further_study'
    | 'civil_service'
    | 'flexible'
    | 'entrepreneurship'
    | 'unemployed'
    | 'other';
  count: number;
}

export interface SaveGraduateEmploymentResult {
  id: number;
  year: number;
  college_id: number;
  destination_type: string;
  destination_label: string;
  count: number;
}

/** POST /api/dashboard/graduate-employment/ */
export function saveGraduateEmploymentStat(
  payload: SaveGraduateEmploymentPayload,
): Promise<SaveGraduateEmploymentResult> {
  return api.post(
    '/dashboard/graduate-employment/',
    payload,
  ) as unknown as Promise<SaveGraduateEmploymentResult>;
}


/** GET /api/dashboard/alerts/ */
export function getDashboardAlerts(): Promise<{ results: DashboardAlertItem[] }> {
  return api.get("/dashboard/alerts/") as unknown as Promise<{ results: DashboardAlertItem[] }>;
}

// TEACHING_WARNING_UNIFY_V1: only the management dashboard uses this unified read-only preview.
export interface UnifiedWarningPreview {
  semester: { id: number; name: string } | null;
  demo_data?: boolean;
  rule_total: number;
  rules_complete: boolean;
  rule_preview: Array<{ key: string; severity: string; title: string; description: string }>;
}

export function getUnifiedWarningPreview(): Promise<UnifiedWarningPreview> {
  return api.get("/ai/overview/") as unknown as Promise<UnifiedWarningPreview>;
}

/** GET /api/dashboard/live-feed/ */
export function getDashboardLiveFeed(params?: { limit?: number }): Promise<{ results: DashboardLiveItem[] }> {
  return api.get("/dashboard/live-feed/", { params }) as unknown as Promise<{ results: DashboardLiveItem[] }>;
}
