const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface UploadResponse {
  filename: string;
  num_chunks: number;
  collection: string;
  message: string;
}

export interface RetrievedChunk {
  id: string;
  text: string;
  source: string;
  chunk_index: number;
  score: number;
}

export interface StudyTopic {
  topic: string;
  summary: string;
  key_concepts: string[];
  suggested_duration_minutes: number;
  priority: "high" | "medium" | "low";
  source_chunks: string[];
}

export interface DailySchedule {
  day: number;
  topics: string[];
  total_minutes: number;
}

export interface StudyPlan {
  goal: string;
  total_topics: number;
  total_hours: number;
  topics: StudyTopic[];
  daily_schedule: DailySchedule[];
  study_tips: string[];
}

export interface StudyPlanResponse {
  query: string;
  plan: StudyPlan;
  retrieved_chunks: RetrievedChunk[];
}

export interface CollectionInfo {
  name: string;
  vectors_count: number;
  status: string;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function uploadDocument(
  file: File,
  clearExisting = false
): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("clear_existing", String(clearExisting));
  const res = await fetch(`${BASE}/api/upload`, { method: "POST", body: form });
  return handleResponse<UploadResponse>(res);
}

export async function generateStudyPlan(
  query: string,
  daysAvailable: number,
  hoursPerDay: number
): Promise<StudyPlanResponse> {
  const res = await fetch(`${BASE}/api/study-plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      days_available: daysAvailable,
      hours_per_day: hoursPerDay,
    }),
  });
  return handleResponse<StudyPlanResponse>(res);
}

export async function getCollectionInfo(): Promise<CollectionInfo> {
  const res = await fetch(`${BASE}/api/collection-info`);
  return handleResponse<CollectionInfo>(res);
}
