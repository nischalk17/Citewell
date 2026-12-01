import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api", async (orig) => ({
  ...(await orig<typeof import("../api")>()),
  uploadDocument: vi.fn(),
  askQuestion: vi.fn(),
  summarizeDocument: vi.fn(),
  translateToNepali: vi.fn(),
}));

import * as api from "../api";
import DocumentWorkspace from "./DocumentWorkspace";

const DOC = { doc_id: "d1", filename: "notes.txt", chunks_created: 3, word_count: 42 };
const NEPALI = "पेरिस";

async function uploadFile() {
  const user = userEvent.setup();
  render(<DocumentWorkspace />);
  await user.upload(
    screen.getByLabelText("Choose a document"),
    new File(["hello"], "notes.txt", { type: "text/plain" }),
  );
  await user.click(screen.getByRole("button", { name: "Upload" }));
  await screen.findByRole("status");
  return user;
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.uploadDocument).mockResolvedValue(DOC);
});

describe("DocumentWorkspace", () => {
  it("hides the workspace until a document is uploaded, and disables Upload with no file", () => {
    render(<DocumentWorkspace />);
    expect(screen.getByRole("button", { name: "Upload" })).toBeDisabled();
    expect(screen.queryByLabelText("Your question")).not.toBeInTheDocument();
  });

  it("upload flow: shows the ready status", async () => {
    await uploadFile();
    expect(screen.getByRole("status")).toHaveTextContent("notes.txt (42 words, 3 chunks)");
  });

  it("ask flow: sends the doc id and question, shows the answer", async () => {
    vi.mocked(api.askQuestion).mockResolvedValue("Paris");
    const user = await uploadFile();
    await user.type(screen.getByLabelText("Your question"), "Capital of France?");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Paris")).toBeInTheDocument();
    expect(api.askQuestion).toHaveBeenCalledWith("d1", "Capital of France?");
  });

  it("summarize flow", async () => {
    vi.mocked(api.summarizeDocument).mockResolvedValue("A short summary.");
    const user = await uploadFile();
    await user.click(screen.getByRole("button", { name: "Summarize" }));
    expect(await screen.findByText("A short summary.")).toBeInTheDocument();
    expect(api.summarizeDocument).toHaveBeenCalledWith("d1");
  });

  it("translate flow: translates the current answer", async () => {
    vi.mocked(api.askQuestion).mockResolvedValue("Paris");
    vi.mocked(api.translateToNepali).mockResolvedValue(NEPALI);
    const user = await uploadFile();
    await user.type(screen.getByLabelText("Your question"), "q");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    await user.click(await screen.findByRole("button", { name: "Translate to Nepali" }));
    expect(await screen.findByText(NEPALI)).toBeInTheDocument();
    expect(api.translateToNepali).toHaveBeenCalledWith("Paris");
  });

  it("error flow: shows the message and the Upload button recovers", async () => {
    vi.mocked(api.uploadDocument).mockRejectedValue(new Error("boom"));
    const user = userEvent.setup();
    render(<DocumentWorkspace />);
    await user.upload(
      screen.getByLabelText("Choose a document"),
      new File(["x"], "a.txt", { type: "text/plain" }),
    );
    await user.click(screen.getByRole("button", { name: "Upload" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong.");
    await waitFor(() => expect(screen.getByRole("button", { name: "Upload" })).toBeEnabled());
  });

  it("a new upload clears the previous results", async () => {
    vi.mocked(api.summarizeDocument).mockResolvedValue("Old summary");
    const user = await uploadFile();
    await user.click(screen.getByRole("button", { name: "Summarize" }));
    await screen.findByText("Old summary");
    await user.click(screen.getByRole("button", { name: "Upload" }));
    await waitFor(() => expect(screen.queryByText("Old summary")).not.toBeInTheDocument());
  });
});
