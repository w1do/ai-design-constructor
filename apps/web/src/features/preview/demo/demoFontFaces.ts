export function collectInterFontFaces(): string {
  if (typeof document === "undefined" || typeof CSSFontFaceRule === "undefined") {
    return "";
  }
  const rules: string[] = [];
  for (const sheet of Array.from(document.styleSheets)) {
    let cssRules: CSSRuleList;
    try {
      cssRules = sheet.cssRules;
    } catch {
      continue;
    }
    for (const rule of Array.from(cssRules)) {
      if (!(rule instanceof CSSFontFaceRule)) {
        continue;
      }
      const css = rule.cssText;
      if (!/font-family:\s*['"]?__Inter(?!_Fallback)/i.test(css)) {
        continue;
      }
      rules.push(css.replace(/font-family:\s*[^;]+;/, "font-family: 'Inter';"));
    }
  }
  return rules.join("\n");
}
