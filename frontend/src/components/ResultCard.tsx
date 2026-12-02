import type { ReactNode } from "react";
import SimpleMarkdown from "./SimpleMarkdown";

interface Props {
  title: string;
  text: string;
  markdown?: boolean;
  children?: ReactNode;
}

export default function ResultCard({ title, text, markdown = false, children }: Props) {
  if (!text) return null;
  return (
    <section className="p-5 bg-surface rounded-xl border border-line">
      <h2 className="font-sans font-semibold mb-2">{title}</h2>
      <div className="mb-3">
        {markdown ? (
          <SimpleMarkdown text={text} />
        ) : (
          <p className="whitespace-pre-wrap leading-relaxed">{text}</p>
        )}
      </div>
      {children}
    </section>
  );
}
