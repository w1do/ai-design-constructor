"use client";

import { Upload, X } from "lucide-react";
import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { useStudioStore } from "@/features/studio/useStudioStore";
import { validateReferenceFile, type ReferenceRejection } from "./validateReference";

interface ReferenceItem {
  id: string;
  name: string;
  url: string;
}

const rejectionText: Record<ReferenceRejection, string> = {
  too_many: ru.studio.references.tooMany,
  invalid_type: ru.studio.references.invalidType,
  too_large: ru.studio.references.tooLarge,
};

export function ReferenceDropzone() {
  const [items, setItems] = useState<ReferenceItem[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const setReferenceCount = useStudioStore((state) => state.setReferenceCount);
  const r = ru.studio.references;

  const acceptFiles = (fileList: FileList | File[]) => {
    const incoming = Array.from(fileList);
    const nextItems = [...items];
    const nextErrors: string[] = [];
    for (const file of incoming) {
      const rejection = validateReferenceFile(
        { name: file.name, type: file.type, size: file.size },
        nextItems.length,
      );
      if (rejection) {
        nextErrors.push(`${file.name}: ${rejectionText[rejection]}`);
        continue;
      }
      nextItems.push({
        id: `${file.name}-${file.size}-${nextItems.length}-${Date.now()}`,
        name: file.name,
        url: URL.createObjectURL(file),
      });
    }
    setItems(nextItems);
    setReferenceCount(nextItems.length);
    setErrors(nextErrors);
  };

  const handleInput = (event: ChangeEvent<HTMLInputElement>) => {
    if (event.target.files) {
      acceptFiles(event.target.files);
    }
    event.target.value = "";
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    if (event.dataTransfer.files.length > 0) {
      acceptFiles(event.dataTransfer.files);
    }
  };

  const remove = (id: string) => {
    const target = items.find((item) => item.id === id);
    if (target) {
      URL.revokeObjectURL(target.url);
    }
    const next = items.filter((item) => item.id !== id);
    setItems(next);
    setReferenceCount(next.length);
  };

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "rounded-xl border border-dashed transition-colors",
        dragging ? "border-primary bg-primary/10" : "border-border bg-surface/50",
      )}
    >
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        className="focus-visible:ring-ring flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left focus-visible:ring-2 focus-visible:outline-none"
      >
        <Upload className="text-muted size-4 shrink-0" />
        <span className="min-w-0 flex-1">
          <span className="text-foreground block truncate text-xs font-medium">
            {dragging ? r.dropActive : r.hint}
          </span>
          <span className="text-muted mt-0.5 block truncate text-[11px]">{r.formats}</span>
        </span>
        <span className="border-border text-muted shrink-0 rounded-full border px-2 py-0.5 text-[11px]">
          {r.counter(items.length)}
        </span>
      </button>
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        multiple
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={handleInput}
      />
      {items.length > 0 ? (
        <ul className="flex flex-wrap gap-2 px-3 pb-2.5" aria-label={r.title}>
          {items.map((item) => (
            <li key={item.id} className="relative">
              <img
                src={item.url}
                alt={item.name}
                className="border-border size-10 rounded-lg border object-cover"
              />
              <button
                type="button"
                aria-label={`${r.remove}: ${item.name}`}
                onClick={() => remove(item.id)}
                className="bg-background text-muted ring-border hover:text-foreground absolute -top-1.5 -right-1.5 grid size-4 place-items-center rounded-full ring-1"
              >
                <X className="size-2.5" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {errors.length > 0 ? (
        <div
          role="alert"
          className="border-danger/30 bg-danger/10 text-danger mx-3 mb-2.5 rounded-lg border px-2.5 py-2 text-[11px]"
        >
          <p className="font-medium">{r.errorsTitle}</p>
          <ul className="mt-1 list-disc pl-4">
            {errors.map((message, index) => (
              <li key={`${message}-${index}`}>{message}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
