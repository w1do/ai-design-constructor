import { ru } from "@/shared/config/ru";
import type { ComponentState, DesignSystemSpec } from "@/shared/spec/schema";
import { brandMark, demoIcon, escapeHtml } from "./demoIcons";

const d = ru.demo;
const c = ru.studio.components;

const stateLabels: Record<ComponentState, string> = {
  default: c.stateDefault,
  hover: c.stateHover,
  focus: c.stateFocus,
  active: c.stateActive,
  disabled: c.stateDisabled,
  loading: c.stateLoading,
  error: c.stateError,
  success: c.stateSuccess,
};

const stateClasses: Record<ComponentState, string> = {
  default: "",
  hover: "dm-btn--hover",
  focus: "dm-btn--focus",
  active: "dm-btn--active",
  disabled: "dm-btn--disabled",
  loading: "dm-btn--loading",
  error: "dm-btn--error",
  success: "dm-btn--success",
};

function buttonVariantClass(name: string): string {
  const key = name.toLowerCase();
  if (key.includes("danger")) {
    return "dm-btn--danger";
  }
  if (key.includes("secondary")) {
    return "dm-btn--secondary";
  }
  if (key.includes("outline")) {
    return "dm-btn--outline";
  }
  if (key.includes("ghost")) {
    return "dm-btn--ghost";
  }
  return "";
}

export function buildPricing(): string {
  const plans = d.pricingPlans
    .map(
      (plan) => `<article class="dm-price${plan.featured ? " dm-price--featured" : ""}">
<div class="dm-price__head"><span class="dm-price__name">${escapeHtml(plan.name)}</span>${plan.featured ? `<span class="dm-price__badge">${escapeHtml(d.pricingPopular)}</span>` : ""}</div>
<div class="dm-price__value">${escapeHtml(plan.price)} <small>${escapeHtml(d.pricingPeriod)}</small></div>
<ul>${plan.features.map((feature) => `<li>${demoIcon("check", 15)}${escapeHtml(feature)}</li>`).join("")}</ul>
<a class="dm-btn${plan.featured ? "" : " dm-btn--outline"}" href="#showcase">${escapeHtml(plan.cta)}</a>
</article>`,
    )
    .join("");
  return `<section class="dm-section" id="pricing"><div class="dm-container">
<div class="dm-section__head dm-section__head--center"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.pricingBadge)}</span><h2>${escapeHtml(d.pricingTitle)}</h2></div>
<div class="dm-price-grid">${plans}</div>
</div></section>`;
}

export function buildFaq(): string {
  const items = d.faqItems
    .map(
      (item, index) =>
        `<details${index === 0 ? " open" : ""}><summary>${escapeHtml(item.question)}</summary><p>${escapeHtml(item.answer)}</p></details>`,
    )
    .join("");
  return `<section class="dm-section" id="faq"><div class="dm-container">
<div class="dm-section__head"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.faqBadge)}</span><h2>${escapeHtml(d.faqTitle)}</h2></div>
<div class="dm-faq">${items}</div>
</div></section>`;
}

export function buildTabsAndTable(): string {
  const tabs = d.tabs
    .map(
      (tab, index) =>
        `<span class="dm-tab${index === 0 ? " dm-tab--active" : ""}" role="tab" aria-selected="${index === 0}">${escapeHtml(tab.label)}</span>`,
    )
    .join("");
  const head = d.tableHead.map((cell) => `<th scope="col">${escapeHtml(cell)}</th>`).join("");
  const rows = d.tableRows
    .map(
      (row) =>
        `<tr>${row
          .map((cell, index) =>
            index === 0
              ? `<th scope="row">${escapeHtml(cell)}</th>`
              : `<td>${escapeHtml(cell)}</td>`,
          )
          .join("")}</tr>`,
    )
    .join("");
  return `<section class="dm-section" id="reviews"><div class="dm-container">
<div class="dm-section__head"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.tabsBadge)}</span><h2>${escapeHtml(d.tabsTitle)}</h2></div>
<div class="dm-tabs" role="tablist" aria-label="${escapeHtml(d.tabsTitle)}">${tabs}</div>
<div class="dm-tabs-panel" role="tabpanel">${escapeHtml(d.tabs[0]?.text ?? "")}</div>
<div class="dm-section__head" style="margin-top:36px"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.tableBadge)}</span><h2>${escapeHtml(d.tableTitle)}</h2></div>
<div class="dm-table-wrap"><table class="dm-table"><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>
</div></section>`;
}

function buildButtonShowcase(spec: DesignSystemSpec): string {
  const button =
    spec.components.find((component) => component.id === "button") ?? spec.components[0];
  if (!button) {
    return "";
  }
  const variants = button.variants
    .map(
      (variant) =>
        `<button type="button" class="dm-btn ${buttonVariantClass(variant.name)}">${escapeHtml(variant.name)}</button>`,
    )
    .join("");
  const primary = button.variants[0];
  const states = primary
    ? primary.states
        .map(
          (state) =>
            `<button type="button" class="dm-btn ${buttonVariantClass(primary.name)} ${stateClasses[state]}"${state === "disabled" ? " disabled" : ""}>${escapeHtml(primary.name)} · ${stateLabels[state]}</button>`,
        )
        .join("")
    : "";
  return `<div class="dm-showcase__block"><h3>${escapeHtml(d.buttonsTitle)}</h3><div class="dm-showcase__row">${variants}</div><div class="dm-showcase__row">${states}</div></div>`;
}

function buildCards(spec: DesignSystemSpec): string {
  const card = spec.components.find((component) => component.id === "card");
  if (!card) {
    return "";
  }
  return card.variants
    .map((variant) => {
      const outlined = variant.name.toLowerCase().includes("outlined");
      return `<div class="dm-card ${outlined ? "dm-card--outlined" : "dm-card--elevated"}"><span class="dm-card__label">Card · ${escapeHtml(variant.name)}</span><h4>${escapeHtml(d.cardsTitle)}</h4><p>${escapeHtml(d.cardText)}</p></div>`;
    })
    .join("");
}

export function buildShowcase(spec: DesignSystemSpec): string {
  const cards = buildCards(spec);
  return `<section class="dm-section" id="showcase"><div class="dm-container">
<div class="dm-section__head"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.showcaseBadge)}</span><h2>${escapeHtml(d.buttonsTitle)}</h2></div>
<div class="dm-showcase">
${buildButtonShowcase(spec)}
<div class="dm-showcase__block"><h3>${escapeHtml(d.inputsTitle)}</h3>
<div class="dm-field"><label for="dm-name">${escapeHtml(d.inputName)}</label><input id="dm-name" class="dm-input" value="${escapeHtml(d.inputNameValue)}" readonly></div>
<div class="dm-field"><label for="dm-email">${escapeHtml(d.inputEmail)}</label><input id="dm-email" class="dm-input dm-input--error" value="${escapeHtml(d.inputEmailValue)}" aria-invalid="true" aria-describedby="dm-email-error" readonly><span id="dm-email-error" class="dm-field__error">${escapeHtml(d.inputError)}</span></div>
<div class="dm-showcase__row"><button type="button" class="dm-btn">${escapeHtml(d.inputsSubmit)}${demoIcon("arrow", 15)}</button></div>
</div>
<div class="dm-showcase__block"><h3>${escapeHtml(d.cardsTitle)}</h3><div class="dm-cards">${cards}</div></div>
<div class="dm-two-col">
<div class="dm-modal-demo"><h3>${escapeHtml(d.modalTitle)}</h3><p>${escapeHtml(d.modalText)}</p><div class="dm-actions"><button type="button" class="dm-btn dm-btn--outline dm-btn--sm">${escapeHtml(d.modalCancel)}</button><button type="button" class="dm-btn dm-btn--sm">${escapeHtml(d.modalAction)}</button></div></div>
<div class="dm-toast-demo"><span class="dm-toast-demo__icon">${demoIcon("check", 16)}</span><div><b>${escapeHtml(d.toastTitle)}</b><span>${escapeHtml(d.toastText)}</span></div></div>
</div>
</div>
</div></section>`;
}

export function buildFooter(): string {
  return `<footer class="dm-footer"><div class="dm-container dm-footer__inner"><span class="dm-brand"><span class="dm-brand__mark">${brandMark()}</span>${escapeHtml(d.brand)}</span><span>${escapeHtml(d.footer)}</span></div></footer>`;
}
