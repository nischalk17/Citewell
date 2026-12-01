import { AxiosError } from "axios";
import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";

function axiosError(status: number | null, data?: unknown): AxiosError {
  const err = new AxiosError("fail");
  if (status !== null) {
    err.response = { status, data } as AxiosError["response"];
  }
  return err;
}

describe("errorMessage", () => {
  it("uses the server's detail string", () => {
    expect(errorMessage(axiosError(413, { detail: "File too large." }))).toBe("File too large.");
  });
  it("uses the first validation message", () => {
    expect(errorMessage(axiosError(422, { detail: [{ msg: "field required" }] }))).toBe(
      "field required",
    );
  });
  it("explains an unreachable server", () => {
    expect(errorMessage(axiosError(null))).toMatch(/Cannot reach the server/);
  });
  it("explains rate limiting", () => {
    expect(errorMessage(axiosError(429, {}))).toMatch(/Too many requests/);
  });
  it("falls back to the status code, then to a generic message", () => {
    expect(errorMessage(axiosError(500, {}))).toBe("Request failed (500).");
    expect(errorMessage(new Error("x"))).toBe("Something went wrong.");
  });
});
