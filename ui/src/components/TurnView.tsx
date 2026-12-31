import { Check, Copy, LoaderCircle } from "lucide-react";
import { useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Source } from "../api";
import type { Turn } from "../hooks/useAgent";
import { ApprovalCard } from "./ApprovalCard";
import { Button } from "./Button";
import { StepRow } from "./Steps";

const PLUGINS = [remarkGfm];

function CopyButton({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () =>
    navigator.clipboard
      ?.writeText(value)
      .then(() => {
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1500);
      })
      .catch(() => undefined);
  return (
    <Button size="icon" className="-ml-2 size-8 text-ink-muted" onClick={copy} aria-label={copied ? "Kopyalandı" : "Yanıtı kopyala"} title="Yanıtı kopyala">
      {copied ? <Check size={15} /> : <Copy size={15} />}
    </Button>
  );
}

/** Addresses are built by our server code, never taken from model output. */
function OutLink({ label, url }: Source) {
  if (!url.startsWith("https://")) return <>{label}</>;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="text-brand underline underline-offset-3">
      {label}
    </a>
  );
}

export function TurnView({ turn, onDecide }: { turn: Turn; onDecide: (approved: boolean) => void }) {
  const working = !turn.final && !turn.error && !turn.stopped && !turn.approval && turn.steps.at(-1)?.status !== "running";
  return (
    <article className="space-y-4">
      <p className="ml-auto w-fit max-w-[85%] rounded-2xl bg-subtle px-4 py-2.5 whitespace-pre-wrap wrap-anywhere">{turn.user}</p>
      <div>
        {turn.steps.map((s) => (
          <StepRow key={s.key} step={s} />
        ))}
        {turn.approval && <ApprovalCard key={turn.approval.id} approval={turn.approval} onDecide={onDecide} />}
        {working && (
          <p className="flex min-h-8 items-center gap-2.5 text-sm text-ink-muted">
            <LoaderCircle size={15} className="animate-spin" aria-hidden="true" />
            Düşünüyor...
          </p>
        )}
        {turn.final && (
          <div className="mt-2">
            {/* Model output is untrusted: raw HTML is never rendered, links and images become plain text. */}
            <div className="prose-answer">
              <Markdown remarkPlugins={PLUGINS} disallowedElements={["a", "img"]} unwrapDisallowed>
                {turn.final}
              </Markdown>
            </div>
            {turn.links && (
              <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                {turn.links.map((l) => (
                  <OutLink key={l.url} {...l} />
                ))}
              </p>
            )}
            {turn.source && (
              <p className="mt-2 text-sm text-ink-muted">
                Kaynak: <OutLink {...turn.source} />
              </p>
            )}
            <CopyButton value={turn.final} />
          </div>
        )}
        {turn.stopped && <p className="mt-1 text-sm text-ink-muted">Yanıt durduruldu.</p>}
        {turn.error && (
          <p role="alert" className="mt-2 rounded-lg bg-critical-soft px-3.5 py-2.5 text-sm text-critical wrap-anywhere">
            İstek tamamlanamadı. {turn.error}
          </p>
        )}
      </div>
    </article>
  );
}
