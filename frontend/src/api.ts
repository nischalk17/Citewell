import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

const http = axios.create({ baseURL: API_URL });

/** Turn any axios/unknown error into a message safe to show the user. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    if (!error.response) return "Cannot reach the server. Is the backend running?";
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

export async function uploadDocument(file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  return (await http.post<UploadResult>("/upload", form)).data;
}

export async function askQuestion(docId: string, question: string, k = 3): Promise<string> {
  const form = new FormData();
  form.append("doc_id", docId);
  form.append("question", question);
  form.append("k", String(k));
  return (await http.post<{ answer: string }>("/ask", form)).data.answer;
}

export async function summarizeDocument(docId: string): Promise<string> {
  const form = new FormData();
  form.append("doc_id", docId);
  return (await http.post<{ summary: string }>("/summarize", form)).data.summary;
}

export async function translateToNepali(text: string): Promise<string> {
  const form = new FormData();
  form.append("text", text);
  return (await http.post<{ nepali_translation: string }>("/translate", form)).data
    .nepali_translation;
}
