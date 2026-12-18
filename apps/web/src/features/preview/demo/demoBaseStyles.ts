import type { DesignSystemSpec, ShadowSpec } from "@/shared/spec/schema";

function shadowColor(shadow: ShadowSpec): string {
  const percent = Math.round(shadow.opacity * 100);
  return `color-mix(in srgb, ${shadow.color} ${percent}%, transparent)`;
}

function shadowCss(shadow: ShadowSpec | null | undefined): string {
  if (!shadow) {
    return "none";
  }
  return `${shadow.offset_x} ${shadow.offset_y} ${shadow.blur} ${shadow.spread} ${shadowColor(shadow)}`;
}

export function buildBaseStyles(spec: DesignSystemSpec): string {
  const c = spec.tokens.colors[spec.meta.default_theme];
  const t = spec.tokens.typography;
  const m = spec.tokens.motion;
  const s = spec.tokens.spacing;
  return `
:root{
  --dm-bg:${c.background};--dm-surface:${c.surface};--dm-surface-2:${c.surface_elevated};
  --dm-text:${c.text_primary};--dm-muted:${c.text_muted};--dm-primary:${c.primary};--dm-on-primary:${c.primary_foreground};
  --dm-secondary:${c.secondary};--dm-accent:${c.primary_hover};--dm-border:${c.border};
  --dm-success:${c.success};--dm-warning:${c.warning};--dm-danger:${c.danger};
  --dm-font:${t.families.body};--dm-font-heading:${t.families.heading};
  --dm-base:${t.sizes.base};--dm-heading-weight:${t.weights.bold};
  --dm-body-weight:${t.weights.regular};--dm-leading:${t.line_heights.normal};
  --dm-section:${s.xxxl};--dm-unit:${s.xs};
  --dm-radius-sm:${spec.tokens.radii.sm};--dm-radius-md:${spec.tokens.radii.md};
  --dm-radius-lg:${spec.tokens.radii.lg};--dm-radius-xl:${spec.tokens.radii.xl};
  --dm-shadow-sm:${shadowCss(spec.tokens.shadows.sm)};--dm-shadow-md:${shadowCss(spec.tokens.shadows.md)};
  --dm-shadow-lg:${shadowCss(spec.tokens.shadows.lg)};--dm-shadow-glow:${shadowCss(spec.tokens.shadows.glow)};
  --dm-motion-fast:${m.durations.fast};--dm-motion-base:${m.durations.normal};--dm-motion-slow:${m.durations.slow};--dm-ease:${m.easings.standard};
}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--dm-bg);color:var(--dm-text);font-family:var(--dm-font);font-size:var(--dm-base);line-height:var(--dm-leading);font-weight:var(--dm-body-weight);-webkit-font-smoothing:antialiased}
h1,h2,h3,h4,p{margin:0}
h1,h2,h3,h4{font-family:var(--dm-font-heading);font-weight:var(--dm-heading-weight);letter-spacing:-.02em;line-height:1.08;text-wrap:balance}
a{color:inherit;text-decoration:none}
button,input{font:inherit;color:inherit}
svg{display:block}
.dm-container{width:100%;max-width:1160px;margin:0 auto;padding:0 clamp(16px,3vw,36px)}
.dm-btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:40px;padding:0 14px;border-radius:var(--dm-radius-md);border:1px solid transparent;background:var(--dm-primary);color:var(--dm-on-primary);font-size:calc(var(--dm-base)*.8);font-weight:600;cursor:pointer;box-shadow:var(--dm-shadow-glow);transition:transform var(--dm-motion-fast) var(--dm-ease),filter var(--dm-motion-fast) var(--dm-ease),background-color var(--dm-motion-fast) var(--dm-ease)}
.dm-btn:hover{filter:brightness(1.1);transform:translateY(-1px)}
.dm-btn:focus-visible{outline:2px solid var(--dm-primary);outline-offset:2px}
.dm-btn--secondary{background:var(--dm-surface-2);color:var(--dm-text);border-color:var(--dm-border);box-shadow:none}
.dm-btn--outline{background:transparent;color:var(--dm-text);border-color:var(--dm-border);box-shadow:none}
.dm-btn--ghost{background:transparent;color:var(--dm-text);border-color:transparent;box-shadow:none}
.dm-btn--ghost:hover,.dm-btn--outline:hover{background:color-mix(in srgb,var(--dm-text) 8%,transparent);filter:none}
.dm-btn--danger{background:var(--dm-danger);color:var(--dm-text);box-shadow:none}
.dm-btn--sm{height:32px;padding:0 11px;font-size:calc(var(--dm-base)*.75);border-radius:var(--dm-radius-sm)}
.dm-btn--block{width:100%}
.dm-btn--hover{filter:brightness(1.1);transform:translateY(-1px)}
.dm-btn--active{filter:brightness(.95);transform:translateY(0) scale(.98)}
.dm-btn--focus{outline:2px solid var(--dm-primary);outline-offset:2px}
.dm-btn--active{filter:brightness(.92)}
.dm-btn--disabled,.dm-btn[disabled]{opacity:.45;cursor:not-allowed;transform:none;filter:none}
.dm-btn--error{border-color:var(--dm-danger);box-shadow:0 0 0 2px color-mix(in srgb,var(--dm-danger) 30%,transparent)}
.dm-btn--success{border-color:var(--dm-success);box-shadow:0 0 0 2px color-mix(in srgb,var(--dm-success) 30%,transparent)}
.dm-btn--loading::after{content:"";width:14px;height:14px;border-radius:50%;border:2px solid currentColor;border-top-color:transparent;animation:dm-spin .7s linear infinite}
@keyframes dm-spin{to{transform:rotate(360deg)}}
.dm-nav{position:sticky;top:0;z-index:30;backdrop-filter:blur(14px);background:color-mix(in srgb,var(--dm-bg) 80%,transparent);border-bottom:1px solid color-mix(in srgb,var(--dm-border) 65%,transparent)}
.dm-nav__inner{display:flex;align-items:center;justify-content:space-between;gap:16px;height:68px}
.dm-brand{display:flex;align-items:center;gap:10px;font-size:calc(var(--dm-base)*1.05);font-weight:700;letter-spacing:-.01em;white-space:nowrap}
.dm-brand__mark{display:grid;place-items:center;width:30px;height:30px;border-radius:9px;background:linear-gradient(135deg,color-mix(in srgb,var(--dm-primary) 75%,#fff),var(--dm-primary));color:var(--dm-on-primary);box-shadow:var(--dm-shadow-glow)}
.dm-nav__links{display:none;align-items:center;gap:24px;font-size:calc(var(--dm-base)*.82);color:var(--dm-muted)}
.dm-nav__links a:hover{color:var(--dm-text)}
@media (min-width:640px){.dm-nav__links{display:flex}}
.dm-hero{position:relative;overflow:hidden;padding:clamp(26px,4vw,44px) 0 clamp(18px,3vw,30px);background:radial-gradient(680px 360px at 78% 6%,color-mix(in srgb,var(--dm-primary) 36%,transparent),transparent 70%),radial-gradient(460px 300px at 8% 92%,color-mix(in srgb,var(--dm-accent) 16%,transparent),transparent 72%)}
.dm-hero__grid{display:grid;gap:32px;align-items:center}
@media (min-width:640px){.dm-hero__grid{grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:24px}}
.dm-eyebrow{display:inline-flex;align-items:center;gap:8px;padding:5px 11px;border:1px solid color-mix(in srgb,var(--dm-primary) 42%,var(--dm-border));border-radius:999px;background:color-mix(in srgb,var(--dm-primary) 12%,transparent);color:var(--dm-text);font-size:calc(var(--dm-base)*.72);font-weight:500;letter-spacing:.01em}
.dm-eyebrow__dot{width:6px;height:6px;border-radius:50%;background:var(--dm-primary)}
.dm-hero h1{margin-top:14px;font-size:clamp(calc(var(--dm-base)*2.3),6.3vw,calc(var(--dm-base)*3.25))}
.dm-hero__lead{margin-top:10px;max-width:30em;color:var(--dm-muted);font-size:calc(var(--dm-base)*.98);line-height:1.55}
.dm-hero__actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
.dm-hero__art{position:relative;display:flex;align-items:center;justify-content:center;min-height:250px}
.dm-orb{position:absolute;width:min(82%,380px);aspect-ratio:1;border-radius:50%;background:conic-gradient(from 210deg,var(--dm-primary),var(--dm-secondary),var(--dm-accent),var(--dm-primary));filter:blur(46px);opacity:.5}
.dm-window{position:relative;width:100%;max-width:420px;overflow:hidden;border-radius:var(--dm-radius-lg);border:1px solid color-mix(in srgb,var(--dm-text) 12%,var(--dm-border));background:color-mix(in srgb,var(--dm-surface) 92%,transparent);box-shadow:var(--dm-shadow-lg)}
.dm-window__bar{display:flex;align-items:center;gap:6px;padding:10px 12px;border-bottom:1px solid var(--dm-border)}
.dm-window__title{margin-left:8px;font-size:calc(var(--dm-base)*.68);color:var(--dm-muted)}
.dm-dot{width:8px;height:8px;border-radius:50%;background:color-mix(in srgb,var(--dm-muted) 45%,transparent)}
.dm-window__body{display:grid;gap:12px;padding:16px}
.dm-chart{position:relative;height:120px;overflow:hidden;border-radius:var(--dm-radius-md);border:1px solid var(--dm-border);background:linear-gradient(180deg,color-mix(in srgb,var(--dm-primary) 24%,transparent),transparent)}
.dm-chart svg{position:absolute;inset:0;width:100%;height:100%}
.dm-stat-row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.dm-stat{padding:10px;border-radius:var(--dm-radius-sm);border:1px solid color-mix(in srgb,var(--dm-border) 70%,transparent);background:color-mix(in srgb,var(--dm-text) 5%,transparent)}
.dm-stat b{display:block;font-size:calc(var(--dm-base)*.92)}
.dm-stat span{display:block;margin-top:2px;font-size:calc(var(--dm-base)*.64);line-height:1.3;color:var(--dm-muted)}
.dm-float{position:absolute;top:10%;right:0;display:none;align-items:center;gap:8px;padding:10px 12px;border-radius:var(--dm-radius-md);border:1px solid var(--dm-border);background:var(--dm-surface);box-shadow:var(--dm-shadow-md);font-size:calc(var(--dm-base)*.8);font-weight:600}
.dm-float--low{top:auto;right:auto;bottom:6%;left:0}
@media (min-width:560px){.dm-float{display:flex}}
.dm-section{padding:clamp(28px,4.5vw,var(--dm-section)) 0}
.dm-section--tight{padding-top:0}
.dm-section__head{max-width:44ch;margin-bottom:28px}
.dm-section__head--center{margin-right:auto;margin-left:auto;text-align:center}
.dm-section h2{margin-top:14px;font-size:clamp(calc(var(--dm-base)*1.55),3.6vw,calc(var(--dm-base)*2.35))}
.dm-section__lead{margin-top:12px;color:var(--dm-muted);line-height:1.6}
.dm-actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:22px}
`;
}
