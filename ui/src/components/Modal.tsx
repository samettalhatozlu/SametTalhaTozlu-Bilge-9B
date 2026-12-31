import clsx from "clsx";
import { X } from "lucide-react";
import { Dialog } from "radix-ui";
import type { ReactNode } from "react";

interface Props {
  title: string;
  description: string;
  side?: "left" | "right";
  dismissible?: boolean;
  onClose: () => void;
  children: ReactNode;
}

/** Accessible dialog (focus trap, Escape, outside click); `side` docks it to that edge. */
export function Modal({ title, description, side, dismissible = true, onClose, children }: Props) {
  return (
    <Dialog.Root open onOpenChange={(open) => !open && dismissible && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 animate-[fade-in_120ms_ease-out] bg-black/35" />
        <Dialog.Content
          className={clsx(
            "fixed z-50 flex animate-[fade-in_120ms_ease-out] flex-col gap-4 border-line bg-surface p-5 text-ink shadow-xl outline-none",
            side
              ? ["inset-y-0 w-[min(360px,90vw)]", side === "left" ? "left-0 border-r" : "right-0 border-l"]
              : "top-1/2 left-1/2 max-h-[min(620px,calc(100dvh-24px))] w-[min(520px,calc(100vw-24px))] -translate-1/2 rounded-2xl border",
          )}
        >
          <div className="pr-8">
            <Dialog.Title className="text-lg font-semibold">{title}</Dialog.Title>
            <Dialog.Description className="mt-1 text-sm text-ink-muted wrap-anywhere">{description}</Dialog.Description>
          </div>
          {dismissible && (
          <Dialog.Close
            aria-label="Kapat"
            className="absolute top-4 right-4 grid size-9 place-items-center rounded-lg text-ink-soft transition-colors hover:bg-subtle"
          >
            <X size={18} />
          </Dialog.Close>
          )}
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
