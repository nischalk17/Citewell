import { useState } from "react";
import Button from "./Button";

interface Props {
  busy: boolean;
  asking: boolean;
  onAsk: (question: string, verify: boolean) => void;
}

export default function AskForm({ busy, asking, onAsk }: Props) {
  const [question, setQuestion] = useState("");
  const [verify, setVerify] = useState(false);
  const disabled = busy || !question.trim();
  return (
    <form
      className="space-y-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (!disabled) onAsk(question, verify);
      }}
    >
      <div className="flex space-x-3">
        <input
          type="text"
          aria-label="Your question"
          placeholder="Ask a question..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="flex-1 border border-gray-300 rounded px-3 py-2 focus:outline-none focus:ring focus:ring-blue-400"
        />
        <Button type="submit" color="green" disabled={disabled}>
          {asking ? "Asking..." : "Ask"}
        </Button>
      </div>
      <label className="flex items-center gap-2 text-sm text-gray-700">
        <input type="checkbox" checked={verify} onChange={(e) => setVerify(e.target.checked)} />
        Verify each claim against its cited source (slower, uses extra model calls)
      </label>
    </form>
  );
}
