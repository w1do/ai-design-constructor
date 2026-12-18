import { describe, expect, it } from "vitest";
import { maxReferenceBytes, validateReferenceFile } from "./validateReference";

function reference(overrides: Partial<{ name: string; type: string; size: number }> = {}) {
  return { name: "reference.png", type: "image/png", size: 2048, ...overrides };
}

describe("validateReferenceFile", () => {
  it("принимает png, jpeg и webp в пределах лимита", () => {
    expect(validateReferenceFile(reference(), 0)).toBeNull();
    expect(validateReferenceFile(reference({ type: "image/jpeg" }), 0)).toBeNull();
    expect(validateReferenceFile(reference({ type: "image/webp" }), 0)).toBeNull();
  });

  it("отклоняет неподдерживаемый формат", () => {
    expect(validateReferenceFile(reference({ type: "image/gif" }), 0)).toBe("invalid_type");
    expect(validateReferenceFile(reference({ type: "image/svg+xml" }), 0)).toBe("invalid_type");
  });

  it("отклоняет файл больше 10 МБ", () => {
    expect(validateReferenceFile(reference({ size: maxReferenceBytes }), 0)).toBeNull();
    expect(validateReferenceFile(reference({ size: maxReferenceBytes + 1 }), 0)).toBe("too_large");
  });

  it("принимает 50-й референс и отклоняет 51-й", () => {
    expect(validateReferenceFile(reference(), 49)).toBeNull();
    expect(validateReferenceFile(reference(), 50)).toBe("too_many");
  });
});
