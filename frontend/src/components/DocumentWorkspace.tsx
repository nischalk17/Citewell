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
    <div className="w-full max-w-3xl p-6 bg-gray-50 rounded-lg shadow-md space-y-6">
      <h1 className="text-2xl font-bold text-center">Ask your document</h1>
      <ErrorBanner message={s.error} />
      <UploadPanel busy={busy} uploading={s.busy === "upload"} onUpload={s.upload} />

      {s.doc && (
        <div className="space-y-4">
          <p role="status" className="text-sm text-green-700">
            Ready: {s.doc.filename} ({s.doc.word_count} words, {s.doc.pages} pages,{" "}
            {s.doc.chunks_created} chunks)
          </p>
          <AskForm busy={busy} asking={s.busy === "ask"} onAsk={s.ask} />
          <Button color="purple" disabled={busy} onClick={s.summarize}>
            {s.busy === "summarize" ? "Summarizing..." : "Summarize"}
          </Button>

          {s.result && (
            <AnswerCard result={s.result}>
              <Button color="yellow" disabled={busy} onClick={s.translate}>
                {s.busy === "translate" ? "Translating..." : "Translate to Nepali"}
              </Button>
            </AnswerCard>
          )}
          <ResultCard title="Summary" text={s.summary} />
          <ResultCard title="Nepali translation" text={s.translation} />
        </div>
      )}
    </div>
  );
}
