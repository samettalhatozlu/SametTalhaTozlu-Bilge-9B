import clsx from "clsx";
import { ArrowUp, ChevronDown, Folder, Globe, Square } from "lucide-react";
import type { RefObject } from "react";
import { Button } from "./Button";

interface Props {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  folder: string | null;
  folderPath?: string;
  onPickFolder: () => void;
  online: boolean;
  onToggleOnline: () => void;
  busy: boolean;
  disabled: boolean;
}

export function Composer({ value, onChange, onSend, onStop, inputRef, folder, folderPath, onPickFolder, online, onToggleOnline, busy, disabled }: Props) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSend();
      }}
      className="rounded-2xl border border-line-strong bg-surface p-2 shadow-sm transition-colors focus-within:border-ink-muted"
    >
      <textarea
        ref={inputRef}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            onSend();
          }
        }}
        autoFocus
        rows={1}
        maxLength={4000}
        disabled={disabled}
        aria-label="Mesajınız"
        placeholder="Bir soru sorun veya yapılacak işi yazın"
        className="field-sizing-content block max-h-48 min-h-11 w-full resize-none bg-transparent px-2.5 py-2 text-base leading-relaxed outline-none"
      />
      <div className="flex items-center justify-between gap-2">
        <Button onClick={onPickFolder} disabled={busy || !folder} title={folderPath} aria-label={`Çalışma klasörü: ${folder ?? ""}. Değiştir`} className="min-w-0 shrink! px-2.5">
          <Folder size={16} className="shrink-0" aria-hidden="true" />
          <span className="truncate">{folder ?? "Bağlanıyor..."}</span>
          <ChevronDown size={14} className="shrink-0" aria-hidden="true" />
        </Button>
        <Button
          onClick={onToggleOnline}
          disabled={busy}
          role="switch"
          aria-checked={online}
          aria-label="İnternet"
          title={online ? "İnternet açık: hava durumu, döviz kuru, yol tarifi ve Vikipedi. Dosyalarınız gönderilmez." : "İnternet kapalı"}
          className={clsx("mr-auto shrink-0 px-2.5", online ? "text-brand!" : "text-ink-muted")}
        >
          <Globe size={16} className="shrink-0" aria-hidden="true" />
          <span className="max-sm:hidden">İnternet {online ? "açık" : "kapalı"}</span>
          <span className="sm:hidden">{online ? "Açık" : "Kapalı"}</span>
        </Button>
        {busy ? (
          <Button key="stop" variant="primary" size="icon" onClick={onStop} aria-label="Durdur" title="Durdur">
            <Square size={13} fill="currentColor" />
          </Button>
        ) : (
          <Button key="send" type="submit" variant="primary" size="icon" disabled={disabled || !value.trim()} aria-label="Gönder" title="Gönder">
            <ArrowUp size={18} />
          </Button>
        )}
      </div>
    </form>
  );
}
