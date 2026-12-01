import { useState } from "react";
import Button from "./Button";

interface Props {
  busy: boolean;
  asking: boolean;
  onAsk: (question: string) => void;
}

export default function AskForm({ busy, asking, onAsk }: Props) {
  const [question, setQuestion] = useState("");
  const disabled = busy || !question.trim();
  return (
    <form
      className="flex space-x-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!disabled) onAsk(question);
      }}
    >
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
    </form>
  );
}
