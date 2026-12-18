import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

process.env.NEXT_PUBLIC_API_MOCKING = process.env.NEXT_PUBLIC_API_MOCKING ?? "true";

afterEach(() => {
  cleanup();
});
