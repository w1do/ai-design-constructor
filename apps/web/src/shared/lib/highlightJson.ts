export type JsonTokenKind = "key" | "string" | "number" | "literal" | "punctuation";

export interface JsonToken {
  text: string;
  kind: JsonTokenKind;
}

const tokenPattern =
  /("(?:\\.|[^"\\])*")\s*:|("(?:\\.|[^"\\])*")|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false|null)\b|([{}[\],:])|(\s+)/g;

export function tokenizeJson(input: string): JsonToken[] {
  const tokens: JsonToken[] = [];
  let lastIndex = 0;
  for (const match of input.matchAll(tokenPattern)) {
    const index = match.index ?? 0;
    if (index > lastIndex) {
      tokens.push({ text: input.slice(lastIndex, index), kind: "punctuation" });
    }
    if (match[1] !== undefined) {
      tokens.push({ text: match[1], kind: "key" });
      tokens.push({ text: ":", kind: "punctuation" });
    } else if (match[2] !== undefined) {
      tokens.push({ text: match[2], kind: "string" });
    } else if (match[3] !== undefined) {
      tokens.push({ text: match[3], kind: "number" });
    } else if (match[4] !== undefined) {
      tokens.push({ text: match[4], kind: "literal" });
    } else if (match[5] !== undefined) {
      tokens.push({ text: match[5], kind: "punctuation" });
    } else if (match[6] !== undefined) {
      tokens.push({ text: match[6], kind: "punctuation" });
    }
    lastIndex = index + match[0].length;
  }
  if (lastIndex < input.length) {
    tokens.push({ text: input.slice(lastIndex), kind: "punctuation" });
  }
  return tokens;
}
