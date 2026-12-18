export type JsonPatchOperation =
  | { op: "replace"; path: string; value: unknown }
  | { op: "add"; path: string; value: unknown }
  | { op: "remove"; path: string };

export type JsonPatch = JsonPatchOperation[];

export class PatchError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PatchError";
  }
}

function parsePointer(path: string): string[] {
  if (path === "") {
    return [];
  }
  if (!path.startsWith("/")) {
    throw new PatchError("Некорректный путь JSON Patch");
  }
  return path
    .slice(1)
    .split("/")
    .map((part) => part.replaceAll("~1", "/").replaceAll("~0", "~"));
}

function toPointer(parts: string[]): string {
  return parts.map((part) => `/${part.replaceAll("~", "~0").replaceAll("/", "~1")}`).join("");
}

type Container = Record<string, unknown> | unknown[];

function getAt(root: unknown, parts: string[]): unknown {
  let current: unknown = root;
  for (const part of parts) {
    if (Array.isArray(current)) {
      const index = Number(part);
      if (!Number.isInteger(index) || index < 0 || index >= current.length) {
        throw new PatchError("Путь JSON Patch не найден");
      }
      current = current[index];
    } else if (current !== null && typeof current === "object") {
      const record = current as Record<string, unknown>;
      if (!(part in record)) {
        throw new PatchError("Путь JSON Patch не найден");
      }
      current = record[part];
    } else {
      throw new PatchError("Путь JSON Patch не найден");
    }
  }
  return current;
}

function getParent(root: unknown, parts: string[]): Container {
  if (parts.length === 0) {
    throw new PatchError("Нельзя изменить корень документа");
  }
  const parent = getAt(root, parts.slice(0, -1));
  if (parent === null || typeof parent !== "object") {
    throw new PatchError("Родительский узел не найден");
  }
  return parent as Container;
}

function applyOperation(root: unknown, operation: JsonPatchOperation): unknown {
  const parts = parsePointer(operation.path);
  const key = parts[parts.length - 1];
  const parent = getParent(root, parts);
  if (Array.isArray(parent)) {
    if (operation.op === "add") {
      const index = key === "-" ? parent.length : Number(key);
      if (!Number.isInteger(index) || index < 0 || index > parent.length) {
        throw new PatchError("Некорректный индекс массива");
      }
      parent.splice(index, 0, operation.value);
      return root;
    }
    const index = Number(key);
    if (!Number.isInteger(index) || index < 0 || index >= parent.length) {
      throw new PatchError("Некорректный индекс массива");
    }
    if (operation.op === "replace") {
      parent[index] = operation.value;
    } else {
      parent.splice(index, 1);
    }
    return root;
  }
  if (operation.op === "remove") {
    if (!(key in parent)) {
      throw new PatchError("Удаляемый ключ не найден");
    }
    delete parent[key];
    return root;
  }
  parent[key] = operation.value;
  return root;
}

export function applyJsonPatch<T>(root: T, patch: JsonPatch): T {
  let next = structuredClone(root);
  for (const operation of patch) {
    next = applyOperation(next, operation) as T;
  }
  return next;
}

export function invertJsonPatch<T>(root: T, patch: JsonPatch): JsonPatch {
  let working: unknown = structuredClone(root);
  const inverse: JsonPatchOperation[] = [];
  for (const operation of patch) {
    const parts = parsePointer(operation.path);
    const key = parts[parts.length - 1];
    const parent = getParent(working, parts);
    if (operation.op === "replace") {
      inverse.push({ op: "replace", path: operation.path, value: getAt(working, parts) });
    } else if (operation.op === "remove") {
      inverse.push({ op: "add", path: operation.path, value: getAt(working, parts) });
    } else if (Array.isArray(parent) && key === "-") {
      const parentPath = toPointer(parts.slice(0, -1));
      inverse.push({ op: "remove", path: `${parentPath}/${parent.length}` });
    } else if (!Array.isArray(parent) && key in parent) {
      inverse.push({
        op: "replace",
        path: operation.path,
        value: (parent as Record<string, unknown>)[key],
      });
    } else {
      inverse.push({ op: "remove", path: operation.path });
    }
    working = applyOperation(working, operation);
  }
  return inverse;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function buildDiff(previous: unknown, next: unknown, path: string, patch: JsonPatch): void {
  if (previous === next) {
    return;
  }
  if (Array.isArray(previous) && Array.isArray(next)) {
    const shared = Math.min(previous.length, next.length);
    for (let index = 0; index < shared; index += 1) {
      buildDiff(previous[index], next[index], `${path}/${index}`, patch);
    }
    if (next.length > previous.length) {
      for (let index = previous.length; index < next.length; index += 1) {
        patch.push({ op: "add", path: `${path}/-`, value: stripUndefined(next[index]) });
      }
    } else if (next.length < previous.length) {
      for (let index = previous.length - 1; index >= next.length; index -= 1) {
        patch.push({ op: "remove", path: `${path}/${index}` });
      }
    }
    return;
  }
  if (isPlainObject(previous) && isPlainObject(next)) {
    const previousKeys = Object.keys(previous);
    const nextKeys = Object.keys(next);
    for (const key of previousKeys) {
      if (!(key in next)) {
        patch.push({ op: "remove", path: `${path}/${escapePointer(key)}` });
      }
    }
    for (const key of nextKeys) {
      const pointer = `${path}/${escapePointer(key)}`;
      if (!(key in previous)) {
        patch.push({ op: "add", path: pointer, value: stripUndefined(next[key]) });
      } else {
        buildDiff(previous[key], next[key], pointer, patch);
      }
    }
    return;
  }
  patch.push({ op: "replace", path, value: stripUndefined(next) });
}

function escapePointer(value: string): string {
  return value.replaceAll("~", "~0").replaceAll("/", "~1");
}

function stripUndefined(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(stripUndefined);
  }
  if (isPlainObject(value)) {
    return Object.fromEntries(
      Object.entries(value)
        .filter(([, item]) => item !== undefined)
        .map(([key, item]) => [key, stripUndefined(item)]),
    );
  }
  return value;
}

export function createJsonPatch(previous: unknown, next: unknown): JsonPatch {
  const patch: JsonPatch = [];
  buildDiff(previous, next, "", patch);
  return patch;
}
