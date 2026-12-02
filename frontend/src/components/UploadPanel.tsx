import { useState } from "react";
import Button from "./Button";

interface Props {
  busy: boolean;
  uploading: boolean;
  onUpload: (file: File) => void;
}

export default function UploadPanel({ busy, uploading, onUpload }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const disabled = !file || busy;
  return (
    <div className="flex items-center space-x-3">
      <input
        type="file"
        accept=".pdf,.docx,.txt"
        aria-label="Choose a document"
        className="border border-line bg-surface rounded-lg px-3 py-2 w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-accent-soft file:px-3 file:py-1 file:text-ink"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />
      <Button variant="primary" disabled={disabled} onClick={() => file && onUpload(file)}>
        {uploading ? "Uploading..." : "Upload"}
      </Button>
    </div>
  );
}
