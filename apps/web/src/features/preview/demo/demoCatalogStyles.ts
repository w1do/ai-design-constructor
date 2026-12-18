export const demoCatalogStyles = `
.dm-catalog{display:grid;gap:28px}
.dm-catalog__category h3{font-size:calc(var(--dm-base)*1.15);margin-bottom:12px}
.dm-catalog__grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}
.dm-catalog__component{display:flex;flex-direction:column;gap:10px;padding:16px;border-radius:var(--dm-radius-lg);border:1px solid var(--dm-border);background:color-mix(in srgb,var(--dm-surface) 86%,transparent);box-shadow:var(--dm-shadow-sm)}
.dm-catalog__component h4{font-size:calc(var(--dm-base)*.95)}
.dm-catalog__states{display:flex;flex-wrap:wrap;gap:6px}
.dm-catalog__state{padding:2px 8px;border-radius:999px;border:1px solid var(--dm-border);font-size:calc(var(--dm-base)*.64);color:var(--dm-muted)}
.dm-catalog__variants{display:flex;flex-direction:column;gap:8px}
.dm-catalog__item{display:flex;align-items:flex-start;gap:8px}
.dm-catalog__badge{display:inline-flex;align-items:center;padding:4px 10px;border-radius:999px;border:1px solid var(--dm-border);background:color-mix(in srgb,var(--dm-primary) 14%,transparent);font-size:calc(var(--dm-base)*.72)}
.dm-catalog__bar{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:var(--dm-radius-md);border:1px solid var(--dm-border);background:var(--dm-surface);font-size:calc(var(--dm-base)*.76)}
.dm-catalog__panel{display:grid;gap:6px;width:100%;padding:10px 12px;border-radius:var(--dm-radius-md);border:1px solid var(--dm-border);background:var(--dm-surface);font-size:calc(var(--dm-base)*.76)}
.dm-catalog__panel summary{cursor:pointer}
.dm-catalog__empty{font-size:calc(var(--dm-base)*.8);color:var(--dm-muted)}
`;
