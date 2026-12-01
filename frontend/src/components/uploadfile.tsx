import { useState } from "react";
import {
  askQuestion,
  errorMessage,
  summarizeDocument,
  translateToNepali,
  uploadDocument,
  type UploadResult,
} from "../api";

type Busy = "" | "upload" | "ask" | "summarize" | "translate";

function UploadFile() {
  const [file, setFile] = useState<File | null>(null);
  const [doc, setDoc] = useState<UploadResult | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [summary, setSummary] = useState("");
  const [translation, setTranslation] = useState("");
  const [busy, setBusy] = useState<Busy>("");
  const [error, setError] = useState("");

  const run = async (kind: Busy, action: () => Promise<void>) => {
    setBusy(kind);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  };

  const handleUpload = () =>
    file &&
    run("upload", async () => {
      const result = await uploadDocument(file);
      setDoc(result);
      setAnswer("");
      setSummary("");
      setTranslation("");
    });

  const handleQuestion = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!doc || !question.trim()) return;
    run("ask", async () => {
      setAnswer(await askQuestion(doc.doc_id, question));
      setTranslation("");
    });
  };

  const handleSummarize = () =>
    doc && run("summarize", async () => setSummary(await summarizeDocument(doc.doc_id)));

  const handleTranslate = () =>
    answer && run("translate", async () => setTranslation(await translateToNepali(answer)));

  const btn = (disabled: boolean, color: string) =>
    `px-4 py-2 rounded transition text-white ${
      disabled ? "bg-gray-400 cursor-not-allowed" : `${color} cursor-pointer`
    }`;

  return (
    <div className="w-full max-w-3xl p-6 bg-gray-50 rounded-lg shadow-md space-y-6">
      <h1 className="text-2xl font-bold text-center">Ask your document</h1>

      {error && (
        <div role="alert" className="p-3 rounded bg-red-50 border border-red-300 text-red-800">
          {error}
        </div>
      )}

      <div className="flex items-center space-x-3">
        <input
          type="file"
          accept=".pdf,.docx,.txt"
          aria-label="Choose a document"
          className="border border-gray-300 rounded px-3 py-2 w-full"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
        <button
          onClick={handleUpload}
          disabled={!file || busy !== ""}
          className={btn(!file || busy !== "", "bg-blue-600 hover:bg-blue-700")}
        >
          {busy === "upload" ? "Uploading..." : "Upload"}
        </button>
      </div>

      {doc && (
        <div className="space-y-4">
          <p role="status" className="text-sm text-green-700">
            Ready: {doc.filename} ({doc.word_count} words, {doc.chunks_created} chunks)
          </p>

          <form onSubmit={handleQuestion} className="flex space-x-3">
            <input
              type="text"
              aria-label="Your question"
              placeholder="Ask a question..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="flex-1 border border-gray-300 rounded px-3 py-2 focus:outline-none focus:ring focus:ring-blue-400"
            />
            <button
              type="submit"
              disabled={busy !== "" || !question.trim()}
              className={btn(busy !== "" || !question.trim(), "bg-green-600 hover:bg-green-700")}
            >
              {busy === "ask" ? "Asking..." : "Ask"}
            </button>
          </form>

          <button
            onClick={handleSummarize}
            disabled={busy !== ""}
            className={btn(busy !== "", "bg-purple-600 hover:bg-purple-700")}
          >
            {busy === "summarize" ? "Summarizing..." : "Summarize"}
          </button>

          {answer && (
            <div className="p-4 bg-white rounded shadow-md border border-gray-200">
              <h2 className="font-semibold mb-2">Answer</h2>
              <p className="mb-3 whitespace-pre-wrap">{answer}</p>
              <button
                onClick={handleTranslate}
                disabled={busy !== ""}
                className={btn(busy !== "", "bg-yellow-500 hover:bg-yellow-600")}
              >
                {busy === "translate" ? "Translating..." : "Translate to Nepali"}
              </button>
            </div>
          )}

          {summary && (
            <div className="p-4 bg-white rounded shadow-md border border-gray-200">
              <h2 className="font-semibold mb-2">Summary</h2>
              <p className="whitespace-pre-wrap">{summary}</p>
            </div>
          )}

          {translation && (
            <div className="p-4 bg-white rounded shadow-md border border-gray-200">
              <h2 className="font-semibold mb-2">Nepali translation</h2>
              <p className="whitespace-pre-wrap">{translation}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default UploadFile;
