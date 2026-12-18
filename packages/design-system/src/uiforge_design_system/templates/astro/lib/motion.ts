export const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";
export const REDUCED_MOTION_CLASS = "motion-reduce:animate-none motion-reduce:transition-none";

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

export function bindReducedMotion(root: ParentNode = document): void {
  const elements = Array.from(root.querySelectorAll<HTMLElement>("[data-animation]"));
  const sync = () => {
    const reduced = prefersReducedMotion();
    for (const element of elements) {
      element.dataset.reducedMotion = reduced ? "true" : "false";
    }
  };
  sync();
  if (typeof window.matchMedia !== "function") return;
  const media = window.matchMedia(REDUCED_MOTION_QUERY);
  if (typeof media.addEventListener === "function") {
    media.addEventListener("change", sync);
  } else if (typeof media.addListener === "function") {
    media.addListener(sync);
  }
}
