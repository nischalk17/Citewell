import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import SimpleMarkdown from "./SimpleMarkdown";

describe("SimpleMarkdown", () => {
  it("renders headings, bold, and lists without raw markers", () => {
    render(<SimpleMarkdown text={"### **Title**\nIntro\n* **A:** one\n* B\n1. x\n2. y"} />);
    expect(screen.getByRole("heading", { name: "Title" })).toBeInTheDocument();
    expect(screen.getAllByRole("list")).toHaveLength(2);
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    expect(document.body.textContent).not.toMatch(/\*\*|###/);
  });

  it("never turns model output into HTML", () => {
    const { container } = render(<SimpleMarkdown text={"<img src=x onerror=alert(1)> **ok**"} />);
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText("ok").tagName).toBe("STRONG");
  });
});
