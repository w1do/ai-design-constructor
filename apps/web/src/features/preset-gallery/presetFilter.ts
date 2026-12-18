export interface PresetFilter {
  query?: string;
  tags?: string[];
}

interface FilterablePreset {
  name: string;
  description?: string | null;
  tags: string[];
}

export function filterPresets<T extends FilterablePreset>(
  presets: T[],
  filter: PresetFilter = {},
): T[] {
  const query = (filter.query ?? "").trim().toLowerCase();
  const tags = filter.tags ?? [];
  return presets.filter((preset) => {
    const matchesQuery =
      !query ||
      preset.name.toLowerCase().includes(query) ||
      (preset.description ?? "").toLowerCase().includes(query) ||
      preset.tags.some((tag) => tag.toLowerCase().includes(query));
    const matchesTags =
      tags.length === 0 ||
      tags.some((tag) => preset.tags.some((item) => item.toLowerCase() === tag.toLowerCase()));
    return matchesQuery && matchesTags;
  });
}
