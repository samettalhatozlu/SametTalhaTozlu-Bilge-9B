export const folderName = (path: string) => path.split(/[\\/]/).filter(Boolean).pop() ?? path;

export const text = (value: unknown) => (typeof value === "string" ? value : JSON.stringify(value));

export function prettyOutput(raw: string): string {
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const [value, unit] = bytes < 1024 ** 2 ? [bytes / 1024, "KB"] : [bytes / 1024 ** 2, "MB"];
  return `${value.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} ${unit}`;
}
