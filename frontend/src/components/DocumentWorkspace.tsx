import { useDocumentSession } from "../hooks/useDocumentSession";
import AnswerCard from "./AnswerCard";
import AskForm from "./AskForm";
import Button from "./Button";
import ErrorBanner from "./ErrorBanner";
import ResultCard from "./ResultCard";
import UploadPanel from "./UploadPanel";

export default function DocumentWorkspace() {
  const s = useDocumentSession();
  const busy = s.busy !== "";

  return (
    <div className="w-full max-w-3xl p-6 sm:p-8 bg-surface rounded-2xl border border-line shadow-sm space-y-6">
      <header className="text-center space-y-1">
        <h1 className="text-3xl font-bold tracking-tight">Ask your document</h1>
        <p className="text-sm text-muted font-serif italic">
          Upload a PDF, DOCX or TXT. Answers cite the page they came from.
        </p>
      </header>
      <ErrorBanner message={s.error} />
      <UploadPanel busy={busy} uploading={s.busy === "upload"} onUpload={s.upload} />

      {s.doc && (
        <div className="space-y-4">
          <p role="status" className="text-sm text-ok-fg">
            Ready: {s.doc.filename} ({s.doc.word_count} words, {s.doc.pages} pages,{" "}
            {s.doc.chunks_created} chunks)
          </p>
          <AskForm busy={busy} asking={s.busy === "ask"} onAsk={s.ask} />
          <Button variant="secondary" disabled={busy} onClick={s.summarize}>
            {s.busy === "summarize" ? "Summarizing..." : "Summarize"}
          </Button>

          {s.result && (
            <AnswerCard result={s.result}>
              <Button variant="secondary" disabled={busy} onClick={s.translate}>
                {s.busy === "translate" ? "Translating..." : "Translate to Nepali"}
              </Button>
            </AnswerCard>
          )}
          <ResultCard title="Summary" text={s.summary} markdown />
          <ResultCard title="Nepali translation" text={s.translation} />
        </div>
      )}
    </div>
  );
}
