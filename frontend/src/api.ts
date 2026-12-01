import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
// Optional. NOTE: anything in a browser bundle is public, so this is a convenience gate for
// private deployments, not a secret. Real multi-user auth is out of scope for now.
const API_KEY = import.meta.env.VITE_API_KEY as string | undefined;

const http = axios.create({
  baseURL: API_URL,
  headers: API_KEY ? { "X-API-Key": API_KEY } : {},
});

/** Turn any axios/unknown error into a message safe to show the user. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    if (!error.response) return "Cannot reach the server. Is the backend running?";
    if (error.response.status === 429) return "Too many requests. Please wait a moment.";
    return `Request failed (${error.response.status}).`;
  }
  return "Something went wrong.";
}

export interface UploadResult {
  doc_id: string;
  filename: string;
  chunks_created: number;
  word_count: number;
}

function form(fields: Record<string, string | Blob>): FormData {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) f.append(k, v);
  return f;
}

export async function uploadDocument(file: File): Promise<UploadResult> {
  return (await http.post<UploadResult>("/upload", form({ file }))).data;
}

export async function askQuestion(docId: string, question: string, k = 3): Promise<string> {
  const body = form({ doc_id: docId, question, k: String(k) });
  return (await http.post<{ answer: string }>("/ask", body)).data.answer;
}

export async function summarizeDocument(docId: string): Promise<string> {
  return (await http.post<{ summary: string }>("/summarize", form({ doc_id: docId }))).data
    .summary;
}

export async function translateToNepali(text: string): Promise<string> {
  return (await http.post<{ nepali_translation: string }>("/translate", form({ text }))).data
    .nepali_translation;
}
