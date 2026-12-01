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
        className="border border-gray-300 rounded px-3 py-2 w-full"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />
      <Button color="blue" disabled={disabled} onClick={() => file && onUpload(file)}>
        {uploading ? "Uploading..." : "Upload"}
      </Button>
    </div>
  );
}
