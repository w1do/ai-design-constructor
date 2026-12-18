import { ru } from "@/shared/config/ru";
import { componentCategories } from "@/shared/spec/categories";
import type { ComponentSpec, ComponentState, DesignSystemSpec } from "@/shared/spec/schema";
import { brandMark, demoIcon, escapeHtml } from "./demoIcons";

const d = ru.demo;
const c = ru.studio.components;

const stateLabels: Record<ComponentState, string> = {
  hover: c.stateHover,
  active: c.stateActive,
  focus: c.stateFocus,
  disabled: c.stateDisabled,
  loading: c.stateLoading,
  error: c.stateError,
};

const stateClasses: Record<ComponentState, string> = {
  hover: "dm-btn--hover",
  active: "dm-btn--active",
  focus: "dm-btn--focus",
  disabled: "dm-btn--disabled",
  loading: "dm-btn--loading",
  error: "dm-btn--error",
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
    spec.components.find((component) => component.name === "Button") ?? spec.components[0];
  if (!button) {
    return "";
  }
  const variants = button.variants
    .map(
      (variant) =>
        `<button type="button" class="dm-btn ${buttonVariantClass(variant)}">${escapeHtml(variant)}</button>`,
    )
    .join("");
  const primary = button.variants[0];
  const states = primary
    ? button.states
        .map(
          (state) =>
            `<button type="button" class="dm-btn ${buttonVariantClass(primary)} ${stateClasses[state]}"${state === "disabled" ? " disabled" : ""}>${escapeHtml(primary)} · ${stateLabels[state]}</button>`,
        )
        .join("")
    : "";
  return `<div class="dm-showcase__block"><h3>${escapeHtml(d.buttonsTitle)}</h3><div class="dm-showcase__row">${variants}</div><div class="dm-showcase__row">${states}</div></div>`;
}

function buildCards(spec: DesignSystemSpec): string {
  const card = spec.components.find((component) => component.name === "Card");
  if (!card) {
    return "";
  }
  return card.variants
    .map((variant) => {
      const outlined = variant.includes("outlined");
      return `<div class="dm-card ${outlined ? "dm-card--outlined" : "dm-card--elevated"}"><span class="dm-card__label">Card · ${escapeHtml(variant)}</span><h4>${escapeHtml(d.cardsTitle)}</h4><p>${escapeHtml(d.cardText)}</p></div>`;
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


function catalogComponentPreview(component: ComponentSpec, variant: string): string {
  const label = `${component.name} · ${variant}`;
  const safeVariant = escapeHtml(variant);
  switch (component.name) {
    case "Button":
      return `<button type="button" class="dm-btn ${buttonVariantClass(variant)}">${safeVariant}</button>`;
    case "Input":
      return `<input class="dm-input${variant === "invalid" ? " dm-input--error" : ""}" value="${safeVariant}" aria-label="${label}" readonly />`;
    case "Select":
      return `<select class="dm-input" aria-label="${label}" disabled><option>${safeVariant}</option></select>`;
    case "Switch":
      return `<button type="button" role="switch" aria-checked="${variant === "compact" ? "false" : "true"}" class="dm-btn dm-btn--outline dm-btn--sm">${safeVariant}</button>`;
    case "Badge":
      return `<span class="dm-catalog__badge">${safeVariant}</span>`;
    case "Card":
    case "PricingCards":
    case "FeatureGrid":
    case "Hero":
      return `<div class="dm-card${variant === "elevated" || variant === "split" ? " dm-card--elevated" : ""}"><span class="dm-card__label">${escapeHtml(label)}</span><h4>${escapeHtml(d.cardsTitle)}</h4><p>${escapeHtml(d.cardText)}</p></div>`;
    case "Navbar":
      return `<div class="dm-catalog__bar"><b>${escapeHtml(d.brand)}</b><span>${escapeHtml(d.navProduct)} · ${escapeHtml(d.navPricing)}</span></div>`;
    case "Accordion":
      return `<details class="dm-catalog__panel"><summary>${escapeHtml(label)}</summary><p>${escapeHtml(d.faqItems[1]?.answer ?? "")}</p></details>`;
    case "Modal":
    case "Dropdown":
    case "Tooltip":
      return `<div class="dm-catalog__panel"><b>${escapeHtml(label)}</b><p>${escapeHtml(d.modalText)}</p></div>`;
    case "Tabs":
      return `<div class="dm-tabs"><span class="dm-tab dm-tab--active">${escapeHtml(d.tabs[0]?.label ?? "")}</span><span class="dm-tab">${escapeHtml(d.tabs[1]?.label ?? "")}</span></div>`;
    case "Table":
      return `<div class="dm-table-wrap"><table class="dm-table"><thead><tr>${d.tableHead.map((cell) => `<th scope="col">${escapeHtml(cell)}</th>`).join("")}</tr></thead><tbody>${d.tableRows.slice(0, 2).map((row) => `<tr>${row.map((cell, index) => (index === 0 ? `<th scope="row">${escapeHtml(cell)}</th>` : `<td>${escapeHtml(cell)}</td>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
    case "Toast":
      return `<div class="dm-toast-demo"><span class="dm-toast-demo__icon">${demoIcon("check", 16)}</span><div><b>${escapeHtml(d.toastTitle)}</b><span>${safeVariant}</span></div></div>`;
    case "Footer":
      return `<div class="dm-catalog__bar"><span>${escapeHtml(d.footer)}</span><span>${safeVariant}</span></div>`;
    case "Form":
      return `<div class="dm-catalog__panel"><b>${escapeHtml(label)}</b><input class="dm-input" value="${escapeHtml(d.inputNameValue)}" aria-label="${escapeHtml(d.inputName)}" readonly /><button type="button" class="dm-btn dm-btn--sm">${escapeHtml(d.inputsSubmit)}</button></div>`;
    case "Avatar":
      return `<span class="dm-catalog__badge">${safeVariant}</span>`;
    default:
      return `<div class="dm-catalog__panel"><b>${escapeHtml(label)}</b></div>`;
  }
}

function buildCatalogComponent(component: ComponentSpec): string {
  const states = component.states
    .map(
      (state) =>
        `<span class="dm-catalog__state" data-state="${escapeHtml(state)}">${escapeHtml(stateLabels[state] ?? state)}</span>`,
    )
    .join("");
  const variants = component.variants
    .map(
      (variant) =>
        `<div class="dm-catalog__item" data-variant="${escapeHtml(variant)}">${catalogComponentPreview(component, variant)}</div>`,
    )
    .join("");
  return `<article class="dm-catalog__component" data-component="${escapeHtml(component.name)}">
<h4>${escapeHtml(component.name)}</h4>
<div class="dm-catalog__states" aria-label="${escapeHtml(d.catalogStates)}">${states}</div>
<div class="dm-catalog__variants">${variants}</div>
</article>`;
}

export function buildComponentCatalog(spec: DesignSystemSpec): string {
  const byName = new Map(spec.components.map((component) => [component.name, component]));
  const categories = Object.entries(componentCategories)
    .map(([category, names]) => {
      const present = names
        .map((name) => byName.get(name))
        .filter((component): component is ComponentSpec => Boolean(component));
      const body = present.length
        ? present.map((component) => buildCatalogComponent(component)).join("")
        : `<p class="dm-catalog__empty">${escapeHtml(d.catalogEmpty)}</p>`;
      return `<section class="dm-catalog__category" data-category="${escapeHtml(category)}">
<h3>${escapeHtml(category)}</h3>
<div class="dm-catalog__grid">${body}</div>
</section>`;
    })
    .join("");
  return `<section class="dm-section" id="components-catalog"><div class="dm-container">
<div class="dm-section__head"><span class="dm-eyebrow"><span class="dm-eyebrow__dot"></span>${escapeHtml(d.showcaseBadge)}</span><h2>${escapeHtml(d.catalogTitle)}</h2><p class="dm-section__lead">${escapeHtml(d.catalogSubtitle)}</p></div>
<div class="dm-catalog">${categories}</div>
</div></section>`;
}
