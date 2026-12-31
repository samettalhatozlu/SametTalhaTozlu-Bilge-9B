import { FileText, Folder, Search } from "lucide-react";
import { useState } from "react";
import type { FileEntry, Info } from "../api";
import { fileSize } from "../format";
import { Modal } from "./Modal";

interface Props {
  files: FileEntry[];
  info: Info;
  onPick: (path: string) => void;
  onClose: () => void;
}

export function FilesPanel({ files, info, onPick, onClose }: Props) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLocaleLowerCase("tr");
  const shown = files.filter((f) => f.path.toLocaleLowerCase("tr").includes(q));

  return (
    <Modal side="right" title="Dosyalar" description={info.workspace} onClose={onClose}>
      {files.length > 8 && (
        <label className="flex h-10 shrink-0 items-center gap-2 rounded-lg border border-line-strong px-3 text-ink-muted focus-within:border-ink-muted">
          <Search size={15} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Dosya ara"
            aria-label="Dosya ara"
            className="w-full bg-transparent text-sm text-ink outline-none"
          />
        </label>
      )}
      <ul className="-mx-2 min-h-0 flex-1 overflow-y-auto">
        {shown.map((f) => (
          <li key={f.path}>
            <button
              type="button"
              onClick={() => onPick(f.path)}
              title="Mesaja ekle"
              className="flex min-h-10 w-full items-center gap-2.5 rounded-lg px-2 text-left text-sm transition-colors hover:bg-subtle"
            >
              {f.type === "dir" ? (
                <Folder size={16} className="shrink-0 text-brand" aria-label="Klasör" />
              ) : (
                <FileText size={16} className="shrink-0 text-ink-muted" aria-hidden="true" />
              )}
              <span className="min-w-0 flex-1 wrap-anywhere">{f.path}</span>
              {f.type === "file" && <span className="shrink-0 text-xs text-ink-muted tabular-nums">{fileSize(f.size_bytes ?? 0)}</span>}
            </button>
          </li>
        ))}
        {shown.length === 0 && (
          <li className="px-2 py-6 text-sm text-ink-muted">{files.length === 0 ? "Bu klasör boş." : "Bu adla dosya bulunamadı."}</li>
        )}
      </ul>
      <p className="text-xs text-ink-muted wrap-anywhere">Model: {info.model}</p>
    </Modal>
  );
}
