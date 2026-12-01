import { useCallback, useState } from "react";
import {
  askQuestion,
  errorMessage,
  summarizeDocument,
  translateToNepali,
  uploadDocument,
  type UploadResult,
} from "../api";

export type Busy = "" | "upload" | "ask" | "summarize" | "translate";

/** All server interaction and result state for one uploaded document. */
export function useDocumentSession() {
  const [doc, setDoc] = useState<UploadResult | null>(null);
  const [answer, setAnswer] = useState("");
  const [summary, setSummary] = useState("");
  const [translation, setTranslation] = useState("");
  const [busy, setBusy] = useState<Busy>("");
  const [error, setError] = useState("");

  const run = useCallback(async (kind: Busy, action: () => Promise<void>) => {
    setBusy(kind);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  const upload = (file: File) =>
    run("upload", async () => {
      setDoc(await uploadDocument(file));
      setAnswer("");
      setSummary("");
      setTranslation("");
    });

  const ask = (question: string) =>
    doc &&
    run("ask", async () => {
      setAnswer(await askQuestion(doc.doc_id, question));
      setTranslation("");
    });

  const summarize = () =>
    doc && run("summarize", async () => setSummary(await summarizeDocument(doc.doc_id)));

  const translate = () =>
    answer && run("translate", async () => setTranslation(await translateToNepali(answer)));

  return { doc, answer, summary, translation, busy, error, upload, ask, summarize, translate };
}
