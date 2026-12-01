import type { ReactNode } from "react";

interface Props {
  title: string;
  text: string;
  children?: ReactNode;
}

export default function ResultCard({ title, text, children }: Props) {
  if (!text) return null;
  return (
    <section className="p-4 bg-white rounded shadow-md border border-gray-200">
      <h2 className="font-semibold mb-2">{title}</h2>
      <p className="mb-3 whitespace-pre-wrap">{text}</p>
      {children}
    </section>
  );
}
