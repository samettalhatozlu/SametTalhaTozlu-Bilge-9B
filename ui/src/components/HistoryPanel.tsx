import clsx from "clsx";
import { Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { ChatSummary, deleteChat, listChats } from "../api";
import { folderName } from "../format";
import { Button } from "./Button";
import { Modal } from "./Modal";

interface Props {
  currentId: string;
  onOpen: (id: string) => Promise<void>;
  onDeleted: (id: string) => void;
  onClose: () => void;
}

const when = (seconds: number) =>
  new Date(seconds * 1000).toLocaleString("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

export function HistoryPanel({ currentId, onOpen, onDeleted, onClose }: Props) {
  const [chats, setChats] = useState<ChatSummary[] | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listChats()
      .then(setChats)
      .catch((e: Error) => setError(e.message));
  }, []);

  const remove = (id: string) =>
    deleteChat(id)
      .then(() => {
        setChats((cs) => cs?.filter((c) => c.id !== id) ?? null);
        setConfirming(null);
        onDeleted(id);
      })
      .catch((e: Error) => setError(e.message));

  return (
    <Modal side="left" title="Geçmiş sohbetler" description="Yalnızca bu bilgisayarda saklanır." onClose={onClose}>
      {error && (
        <p role="alert" className="text-sm text-critical">
          {error}
        </p>
      )}
      <ul className="-mx-2 min-h-0 flex-1 space-y-0.5 overflow-y-auto">
        {chats?.map((c) =>
          confirming === c.id ? (
            <li key={c.id} className="rounded-lg bg-subtle p-3 text-sm">
              <p className="wrap-anywhere">“{c.title}” sohbeti silinsin mi? Dosyalarınıza dokunulmaz.</p>
              <div className="mt-2 flex gap-2">
                <Button variant="primary" onClick={() => void remove(c.id)}>
                  Sil
                </Button>
                <Button variant="outline" onClick={() => setConfirming(null)}>
                  Vazgeç
                </Button>
              </div>
            </li>
          ) : (
            <li key={c.id} className={clsx("flex items-center rounded-lg transition-colors hover:bg-subtle", c.id === currentId && "bg-subtle")}>
              <button
                type="button"
                aria-current={c.id === currentId || undefined}
                onClick={() => onOpen(c.id).catch((e: Error) => setError(e.message))}
                className="min-w-0 flex-1 px-2 py-2 text-left"
              >
                <span className="block truncate text-sm">{c.title}</span>
                <span className="block truncate text-xs text-ink-muted">
                  {when(c.updated)} · {folderName(c.workspace)}
                </span>
              </button>
              <Button size="icon" className="text-ink-muted" aria-label={`Sohbeti sil: ${c.title}`} title="Sohbeti sil" onClick={() => setConfirming(c.id)}>
                <Trash2 size={15} />
              </Button>
            </li>
          ),
        )}
        {chats?.length === 0 && <li className="px-2 py-6 text-sm text-ink-muted">Henüz kayıtlı sohbet yok.</li>}
      </ul>
    </Modal>
  );
}
