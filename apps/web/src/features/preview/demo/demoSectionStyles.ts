export const demoSectionStyles = `
.dm-features{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px;padding-top:2px}
.dm-feature{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:var(--dm-radius-md);border:1px solid color-mix(in srgb,var(--dm-border) 80%,transparent);background:color-mix(in srgb,var(--dm-surface) 82%,transparent)}
.dm-feature__icon{display:grid;place-items:center;flex:none;width:32px;height:32px;border-radius:10px;background:color-mix(in srgb,var(--dm-primary) 16%,transparent);color:var(--dm-primary)}
.dm-feature span:last-child{font-size:calc(var(--dm-base)*.78);line-height:1.3}
.dm-benefits{display:grid;gap:24px;align-items:center}
@media (min-width:640px){.dm-benefits{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
.dm-benefit-list{display:grid;gap:10px}
.dm-benefit{display:flex;align-items:flex-start;gap:10px;padding:11px 12px;border-radius:var(--dm-radius-md);border:1px solid var(--dm-border);background:color-mix(in srgb,var(--dm-surface) 86%,transparent);box-shadow:var(--dm-shadow-sm)}
.dm-benefit__icon{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:10px;background:color-mix(in srgb,var(--dm-primary) 16%,transparent);color:var(--dm-primary)}
.dm-benefit b{display:block;font-size:calc(var(--dm-base)*.86)}
.dm-benefit p{margin-top:2px;font-size:calc(var(--dm-base)*.76);color:var(--dm-muted)}
.dm-price-grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));align-items:stretch}
.dm-price{display:flex;flex-direction:column;gap:14px;padding:22px;border-radius:var(--dm-radius-lg);border:1px solid var(--dm-border);background:var(--dm-surface);box-shadow:var(--dm-shadow-sm)}
.dm-price--featured{border-color:var(--dm-primary);background:linear-gradient(180deg,color-mix(in srgb,var(--dm-primary) 10%,var(--dm-surface)),var(--dm-surface));box-shadow:var(--dm-shadow-glow)}
.dm-price__head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.dm-price__name{font-size:calc(var(--dm-base)*.92);font-weight:600}
.dm-price__badge{padding:3px 9px;border-radius:999px;background:var(--dm-primary);color:var(--dm-on-primary);font-size:calc(var(--dm-base)*.62);font-weight:600}
.dm-price__value{font-family:var(--dm-font-heading);font-size:calc(var(--dm-base)*2);font-weight:var(--dm-heading-weight);letter-spacing:-.02em}
.dm-price__value small{font-family:var(--dm-font);font-size:calc(var(--dm-base)*.7);font-weight:400;color:var(--dm-muted);letter-spacing:0}
.dm-price ul{display:grid;gap:8px;margin:0;padding:0;list-style:none;font-size:calc(var(--dm-base)*.78);color:var(--dm-muted)}
.dm-price li{display:flex;align-items:center;gap:8px}
.dm-price li svg{flex:none;color:var(--dm-success)}
.dm-price .dm-btn{margin-top:auto}
.dm-faq{display:grid;gap:10px;max-width:760px}
.dm-faq details{border:1px solid var(--dm-border);border-radius:var(--dm-radius-md);background:var(--dm-surface);padding:0 16px}
.dm-faq summary{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 0;cursor:pointer;font-size:calc(var(--dm-base)*.9);font-weight:600;list-style:none}
.dm-faq summary::-webkit-details-marker{display:none}
.dm-faq summary::after{content:"+";color:var(--dm-muted);font-size:18px;line-height:1}
.dm-faq details[open] summary::after{content:"×"}
.dm-faq p{padding:0 0 14px;font-size:calc(var(--dm-base)*.82);line-height:1.6;color:var(--dm-muted)}
.dm-tabs{display:flex;gap:4px;margin-top:18px;border-bottom:1px solid var(--dm-border);overflow-x:auto}
.dm-tab{padding:10px 14px;border-bottom:2px solid transparent;color:var(--dm-muted);font-size:calc(var(--dm-base)*.82);font-weight:500;white-space:nowrap}
.dm-tab--active{border-bottom-color:var(--dm-primary);color:var(--dm-text)}
.dm-tabs-panel{margin-top:14px;padding:16px;border:1px solid var(--dm-border);border-radius:var(--dm-radius-md);background:var(--dm-surface);font-size:calc(var(--dm-base)*.85);line-height:1.6;color:var(--dm-muted)}
.dm-table-wrap{margin-top:18px;overflow:hidden;border:1px solid var(--dm-border);border-radius:var(--dm-radius-md);background:var(--dm-surface)}
.dm-table{width:100%;border-collapse:collapse;font-size:calc(var(--dm-base)*.78)}
.dm-table th{padding:10px 14px;text-align:left;font-weight:600;color:var(--dm-muted);background:color-mix(in srgb,var(--dm-text) 4%,transparent);border-bottom:1px solid var(--dm-border)}
.dm-table td{padding:11px 14px;border-bottom:1px solid color-mix(in srgb,var(--dm-border) 60%,transparent)}
.dm-table tbody th{padding:11px 14px;text-align:left;font-weight:600;color:var(--dm-text);border-bottom:1px solid color-mix(in srgb,var(--dm-border) 60%,transparent);background:none}
.dm-table tr:last-child td,.dm-table tr:last-child th{border-bottom:0}
.dm-table tbody tr:hover{background:color-mix(in srgb,var(--dm-text) 3%,transparent)}
.dm-two-col{display:grid;gap:18px;align-items:start}
@media (min-width:760px){.dm-two-col{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
.dm-modal-demo{padding:22px;border-radius:var(--dm-radius-lg);border:1px solid color-mix(in srgb,var(--dm-text) 14%,var(--dm-border));background:var(--dm-surface);box-shadow:var(--dm-shadow-lg)}
.dm-modal-demo h3{font-size:calc(var(--dm-base)*1.05)}
.dm-modal-demo p{margin-top:8px;color:var(--dm-muted);font-size:calc(var(--dm-base)*.82);line-height:1.55}
.dm-modal-demo .dm-actions{margin-top:18px}
.dm-toast-demo{display:flex;align-items:flex-start;gap:12px;padding:14px;border-radius:var(--dm-radius-md);border:1px solid color-mix(in srgb,var(--dm-success) 45%,var(--dm-border));background:var(--dm-surface);box-shadow:var(--dm-shadow-md)}
.dm-toast-demo__icon{display:grid;place-items:center;flex:none;width:30px;height:30px;border-radius:50%;background:color-mix(in srgb,var(--dm-success) 18%,transparent);color:var(--dm-success)}
.dm-toast-demo b{display:block;font-size:calc(var(--dm-base)*.82)}
.dm-toast-demo span{display:block;margin-top:2px;font-size:calc(var(--dm-base)*.72);color:var(--dm-muted)}
.dm-showcase{display:grid;gap:28px}
.dm-showcase__block h3,.dm-showcase__block h4{font-size:calc(var(--dm-base)*1.1)}
.dm-showcase__row{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:14px}
.dm-field{display:grid;gap:6px;max-width:340px;margin-top:12px}
.dm-field label{font-size:calc(var(--dm-base)*.74);color:var(--dm-muted)}
.dm-input{height:42px;width:100%;padding:0 12px;border-radius:var(--dm-radius-sm);border:1px solid var(--dm-border);background:var(--dm-surface);color:var(--dm-text);font-size:calc(var(--dm-base)*.85);outline:none}
.dm-input:focus{border-color:var(--dm-primary);box-shadow:0 0 0 3px color-mix(in srgb,var(--dm-primary) 22%,transparent)}
.dm-input--error{border-color:var(--dm-danger)}
.dm-field__error{font-size:calc(var(--dm-base)*.7);color:var(--dm-danger)}
.dm-cards{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));margin-top:14px}
.dm-card{padding:18px;border-radius:var(--dm-radius-lg);border:1px solid var(--dm-border);background:var(--dm-surface)}
.dm-card--elevated{box-shadow:var(--dm-shadow-md)}
.dm-card--outlined{box-shadow:none}
.dm-card__label{font-size:calc(var(--dm-base)*.66);letter-spacing:.04em;text-transform:uppercase;color:var(--dm-muted)}
.dm-card h4{margin-top:8px;font-size:calc(var(--dm-base)*1.02)}
.dm-card p{margin-top:6px;font-size:calc(var(--dm-base)*.78);line-height:1.55;color:var(--dm-muted)}
.dm-footer{border-top:1px solid var(--dm-border);padding:22px 0 30px;color:var(--dm-muted);font-size:calc(var(--dm-base)*.75)}
.dm-footer__inner{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
`;
