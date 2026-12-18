"use client";

import { useEffect, useState } from "react";
import type { ReactNode, RefObject } from "react";
import { MotionConfig, motion } from "framer-motion";

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

export function usePrefersReducedMotion(): boolean {
  const [prefersReduced, setPrefersReduced] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(REDUCED_MOTION_QUERY);
    const update = () => setPrefersReduced(media.matches);
    update();
    if (typeof media.addEventListener === "function") {
      media.addEventListener("change", update);
      return () => media.removeEventListener("change", update);
    }
    media.addListener(update);
    return () => media.removeListener(update);
  }, []);
  return prefersReduced;
}

export const reducedMotionClass = "motion-reduce:animate-none motion-reduce:transition-none";

export function MotionSafe({ children }: { children: ReactNode }) {
  const prefersReduced = usePrefersReducedMotion();
  return (
    <MotionConfig reducedMotion="user">
      <div
        data-reduced-motion={prefersReduced ? "true" : "false"}
        className={prefersReduced ? reducedMotionClass : "contents"}
      >
        {children}
      </div>
    </MotionConfig>
  );
}

export function StaticMotion({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={["motion-reduce:animate-none motion-reduce:transition-none", className].filter(Boolean).join(" ")}>{children}</div>;
}

export function FadeIn({
  children,
  delay = 0,
  className = "",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
}) {
  const prefersReduced = usePrefersReducedMotion();
  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export type GsapLike = {
  context: (fn: () => void, scope?: unknown) => { revert: () => void };
  fromTo: (
    target: unknown,
    from: Record<string, unknown>,
    to: Record<string, unknown>,
  ) => unknown;
};

export async function loadGsap(): Promise<GsapLike | null> {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return null;
  if (window.matchMedia(REDUCED_MOTION_QUERY).matches) return null;
  const module = await import("gsap");
  return (module.gsap ?? module.default) as GsapLike;
}

export function useGsapReveal<T extends HTMLElement>(
  ref: RefObject<T | null>,
  enabled = true,
): void {
  const prefersReduced = usePrefersReducedMotion();
  useEffect(() => {
    if (prefersReduced || !enabled || !ref.current) return;
    let cancelled = false;
    let context: { revert: () => void } | undefined;
    void loadGsap().then((gsap) => {
      if (!gsap || cancelled || !ref.current) return;
      context = gsap.context(() => {
        gsap.fromTo(
          ref.current,
          { opacity: 0, y: 16 },
          { opacity: 1, y: 0, duration: 0.45, ease: "power2.out" },
        );
      }, ref);
    });
    return () => {
      cancelled = true;
      context?.revert();
    };
  }, [prefersReduced, enabled, ref]);
}
