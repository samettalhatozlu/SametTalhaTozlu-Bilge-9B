import { TOOL_LABELS } from "../api";
import { text } from "../format";
import type { Approval } from "../hooks/useAgent";
import { Button } from "./Button";

interface Props {
  approval: Approval;
  onDecide: (approved: boolean) => void;
}

/** Asks in plain words; every argument the tool will receive stays visible. */
export function ApprovalCard({ approval, onDecide }: Props) {
  const { name, args } = approval;
  const exists = approval.overwrites;
  const shown = new Set<string>(["dry_run"]);
  const use = (key: string) => {
    shown.add(key);
    return <strong className="font-semibold wrap-anywhere">{text(args[key])}</strong>;
  };

  let question;
  if (name === "create_folder") question = <>{use("path")} klasörü oluşturulsun mu?</>;
  else if (name === "move_file") question = <>{use("source")} şuraya taşınsın mı: {use("destination")}</>;
  else if (name === "write_note") question = exists ? <>{use("path")} dosyası değiştirilsin mi?</> : <>{use("path")} dosyası oluşturulsun mu?</>;
  else question = <>Bu işlem yapılsın mı: {TOOL_LABELS[name] ?? name}</>;
  const rest = Object.entries(args).filter(([k]) => !shown.has(k));

  return (
    <section aria-label="Onayınız gerekiyor" className="my-3 rounded-xl border border-caution-line bg-caution-soft p-4">
      <p className="leading-relaxed">{question}</p>
      {exists && <p className="mt-1 text-sm text-caution">Bu dosya zaten var. Onaylarsanız içeriği aşağıdakiyle değişir; eski hali aynı klasörde “.yedek” adıyla saklanır.</p>}
      {rest.map(([k, v]) => (
        <div key={k} className="mt-3">
          {k !== "content" && <p className="mb-1 text-xs text-ink-muted">{k}</p>}
          <pre className="max-h-60 overflow-auto rounded-lg border border-line bg-surface p-3 font-sans text-sm whitespace-pre-wrap wrap-anywhere">
            {text(v)}
          </pre>
        </div>
      ))}
      <div className="mt-4 flex gap-2 max-sm:*:flex-1">
        <Button variant="primary" size="md" disabled={approval.sending} onClick={() => onDecide(true)}>
          Onayla
        </Button>
        <Button variant="outline" size="md" disabled={approval.sending} onClick={() => onDecide(false)}>
          Reddet
        </Button>
      </div>
    </section>
  );
}
