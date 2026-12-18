import { ru } from "@/shared/config/ru";

export function contrastMessage(ratio: number | undefined, required: number | undefined): string {
  return ru.studio.editor.errorContrast
    .replace("{ratio}", ratio === undefined ? "—" : ratio.toFixed(2))
    .replace("{required}", required === undefined ? "4.5" : String(required));
}
