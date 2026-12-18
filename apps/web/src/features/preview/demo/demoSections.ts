import { ru } from "@/shared/config/ru";
import { brandMark, demoIcon, escapeHtml } from "./demoIcons";

const d = ru.demo;

export function buildNav(): string {
  return `<header class="dm-nav"><div class="dm-container dm-nav__inner">
<div class="dm-brand"><span class="dm-brand__mark">${brandMark()}</span>${escapeHtml(d.brand)}</div>
<nav class="dm-nav__links" aria-label="Навигация демо-страницы">
<a href="#features">${escapeHtml(d.navProduct)}</a>
<a href="#benefits">${escapeHtml(d.navSolutions)}</a>
<a href="#pricing">${escapeHtml(d.navPricing)}</a>
<a href="#faq">${escapeHtml(d.navReviews)}</a>
</nav>
<a class="dm-btn dm-btn--sm" href="#pricing">${escapeHtml(d.start)}${demoIcon("arrow", 14)}</a>
</div></header>`;
}

export function buildHero(): string {
  const miniStats = d.miniStats
    .map(
      (stat) =>
        `<div class="dm-stat"><b>${escapeHtml(stat.value)}</b><span>${escapeHtml(stat.label)}</span></div>`,
    )
    .join("");
  return `<section class="dm-hero"><div class="dm-container dm-hero__grid">
<div>
<span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.badge)}</span>
<h1>${escapeHtml(d.title)}</h1>
<p class="dm-hero__lead">${escapeHtml(d.subtitle)}</p>
<div class="dm-hero__actions">
<a class="dm-btn" href="#pricing">${escapeHtml(d.start)}${demoIcon("arrow", 16)}</a>
<a class="dm-btn dm-btn--ghost" href="#showcase">${demoIcon("play", 16)}${escapeHtml(d.watchDemo)}</a>
</div>
</div>
<div class="dm-hero__art" aria-hidden="true">
<div class="dm-orb"></div>
<div class="dm-window">
<div class="dm-window__bar"><span class="dm-dot"></span><span class="dm-dot"></span><span class="dm-dot"></span><span class="dm-window__title">${escapeHtml(d.dashboardTitle)}</span></div>
<div class="dm-window__body">
<div class="dm-chart"><svg viewBox="0 0 320 120" preserveAspectRatio="none"><defs><linearGradient id="dm-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--dm-primary)" stop-opacity=".55"/><stop offset="1" stop-color="var(--dm-primary)" stop-opacity="0"/></linearGradient></defs><path d="M0 98 C38 88 54 72 80 76 C110 80 120 52 150 58 C180 64 196 36 226 40 C256 44 272 18 320 10 L320 120 L0 120 Z" fill="url(#dm-area)"/><path d="M0 98 C38 88 54 72 80 76 C110 80 120 52 150 58 C180 64 196 36 226 40 C256 44 272 18 320 10" fill="none" stroke="var(--dm-primary)" stroke-width="2.5"/></svg></div>
<div class="dm-stat-row">${miniStats}</div>
</div>
</div>
<div class="dm-float">${demoIcon("bolt", 16)}<span>${escapeHtml(d.chartValue)}</span></div>
<div class="dm-float dm-float--low">${demoIcon("check", 16)}<span>${escapeHtml(d.badgeAccessibility)}</span></div>
</div>
</div></section>`;
}

export function buildFeatures(): string {
  const items = d.stats
    .map(
      (item) =>
        `<div class="dm-feature"><span class="dm-feature__icon">${demoIcon(item.icon, 18)}</span><span>${escapeHtml(item.label)}</span></div>`,
    )
    .join("");
  return `<section class="dm-section dm-section--tight" id="features"><div class="dm-container"><div class="dm-features">${items}</div></div></section>`;
}

export function buildBenefits(): string {
  const items = d.benefits
    .map(
      (item) =>
        `<div class="dm-benefit"><span class="dm-benefit__icon">${demoIcon(item.icon, 18)}</span><div><b>${escapeHtml(item.title)}</b><p>${escapeHtml(item.text)}</p></div></div>`,
    )
    .join("");
  return `<section class="dm-section" id="benefits"><div class="dm-container dm-benefits">
<div>
<span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.benefitsBadge)}</span>
<h2>${escapeHtml(d.benefitsTitle)}</h2>
<p class="dm-section__lead">${escapeHtml(d.benefitsText)}</p>
<div class="dm-actions"><a class="dm-btn" href="#pricing">${escapeHtml(d.benefitsAction)}${demoIcon("arrow", 16)}</a></div>
</div>
<div class="dm-benefit-list">${items}</div>
</div></section>`;
}
