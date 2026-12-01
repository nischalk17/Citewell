import type { ReactNode } from "react";
import type { AskResult, ClaimCheck } from "../api";

const BADGE: Record<ClaimCheck["status"], { label: string; cls: string }> = {
  supported: { label: "Supported", cls: "bg-green-100 text-green-800" },
  unsupported: { label: "Not supported by its source", cls: "bg-red-100 text-red-800" },
  uncited: { label: "No citation", cls: "bg-yellow-100 text-yellow-800" },
};

interface Props {
  result: AskResult;
  children?: ReactNode;
}

export default function AnswerCard({ result, children }: Props) {
  const { answerable, abstained_by: by, sources, cited, verification } = result;
  return (
    <section className="p-4 bg-white rounded shadow-md border border-gray-200 space-y-3">
      <h2 className="font-semibold">Answer</h2>
      <p className="whitespace-pre-wrap">{result.answer}</p>

      {!answerable && (
        <p role="note" className="text-sm text-gray-600">
          {by === "retrieval_gate"
            ? `Nothing in the document was close enough to your question (best match ${result.top_score.toFixed(2)}).`
            : "The model could not find this in the document."}
        </p>
      )}

      {verification && (
        <ul aria-label="Claim checks" className="space-y-1 text-sm">
          {verification.map((c, i) => (
            <li key={i} className="flex flex-wrap items-center gap-2">
              <span className={`px-2 py-0.5 rounded ${BADGE[c.status].cls}`}>
                {BADGE[c.status].label}
              </span>
              <span>{c.text}</span>
            </li>
          ))}
        </ul>
      )}

      {sources.length > 0 && (
        <details>
          <summary className="cursor-pointer text-sm text-blue-700">
            Sources ({sources.length}; cited: {cited.length ? cited.join(", ") : "none"})
          </summary>
          <ol className="mt-2 space-y-2 text-sm">
            {sources.map((s) => (
              <li key={s.id} className={cited.includes(s.id) ? "font-medium" : "text-gray-600"}>
                <span className="font-mono">[{s.id}]</span>{" "}
                {s.page ? `page ${s.page}, ` : ""}relevance {s.score.toFixed(2)}
                <blockquote className="border-l-4 border-gray-300 pl-3 mt-1 font-normal">
                  {s.text}
                </blockquote>
              </li>
            ))}
          </ol>
        </details>
      )}
      {children}
    </section>
  );
}
