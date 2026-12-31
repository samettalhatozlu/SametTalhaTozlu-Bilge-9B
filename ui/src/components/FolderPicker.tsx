import { ArrowUp, ChevronRight, Folder } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { FolderListing, Info, browseFolders, changeWorkspace } from "../api";
import { Button } from "./Button";
import { Modal } from "./Modal";

/** Lets the user browse their own folders and choose the one the assistant may access. */
export function FolderPicker({ current, onClose, onChanged }: { current?: string; onClose: () => void; onChanged: (info: Info) => void }) {
  const [listing, setListing] = useState<FolderListing | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const open = useCallback((path?: string) => {
    setError(null);
    browseFolders(path)
      .then(setListing)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    browseFolders(current)
      .then(setListing)
      .catch(() => open()); // moved, deleted or outside the home folder: start at the top
  }, [current, open]);

  const choose = async () => {
    if (!listing) return;
    setSaving(true);
    setError(null);
    try {
      onChanged(await changeWorkspace(listing.path));
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  };

  return (
    <Modal title="Klasör seç" description="Asistan yalnızca seçtiğiniz klasöre ve içindekilere erişir." onClose={onClose}>
      <div className="flex items-center gap-2 text-sm text-ink-soft">
        <Button
          variant="outline"
          size="icon"
          aria-label="Üst klasöre çık"
          title="Üst klasöre çık"
          disabled={!listing?.parent}
          onClick={() => listing?.parent && open(listing.parent)}
        >
          <ArrowUp size={16} />
        </Button>
        <span className="min-w-0 wrap-anywhere">{listing?.path ?? "Yükleniyor..."}</span>
      </div>

      <ul className="min-h-40 flex-1 overflow-y-auto rounded-xl border border-line p-1.5">
        {listing?.folders.map((f) => (
          <li key={f.path}>
            <button
              type="button"
              onClick={() => open(f.path)}
              className="flex min-h-10 w-full items-center gap-2.5 rounded-lg px-2.5 text-left text-sm transition-colors hover:bg-subtle"
            >
              <Folder size={16} className="shrink-0 text-brand" aria-hidden="true" />
              <span className="min-w-0 flex-1 wrap-anywhere">{f.name}</span>
              <ChevronRight size={15} className="shrink-0 text-ink-muted" aria-hidden="true" />
            </button>
          </li>
        ))}
        {listing?.folders.length === 0 && <li className="px-2.5 py-6 text-sm text-ink-muted">Alt klasör yok.</li>}
      </ul>

      {error ? (
        <p role="alert" className="text-sm text-critical">
          {error}
        </p>
      ) : (
        <p className="text-sm text-ink-muted">{listing?.reason ?? "Klasör değişince yeni bir sohbet başlar."}</p>
      )}

      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="outline" size="md" onClick={onClose}>
          Vazgeç
        </Button>
        <Button variant="primary" size="md" onClick={choose} disabled={!listing?.selectable || saving} className="min-w-0 shrink">
          <span className="truncate">{saving ? "Açılıyor..." : "Bu klasörü kullan"}</span>
        </Button>
      </div>
    </Modal>
  );
}
