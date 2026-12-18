export type ReferenceRejection = "too_many" | "invalid_type" | "too_large";

export interface ReferenceMeta {
  name: string;
  type: string;
  size: number;
}

export const maxReferences = 50;
export const maxReferenceBytes = 10 * 1024 * 1024;
const allowedTypes = ["image/png", "image/jpeg", "image/webp"];

export function validateReferenceFile(
  file: ReferenceMeta,
  existingCount: number,
): ReferenceRejection | null {
  if (!allowedTypes.includes(file.type)) {
    return "invalid_type";
  }
  if (file.size > maxReferenceBytes) {
    return "too_large";
  }
  if (existingCount >= maxReferences) {
    return "too_many";
  }
  return null;
}
