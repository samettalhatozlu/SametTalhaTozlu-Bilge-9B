import clsx from "clsx";
import {
  Calculator,
  ChevronRight,
  CircleAlert,
  FileText,
  Folder,
  FolderInput,
  FolderPlus,
  Globe,
  LoaderCircle,
  NotebookPen,
  Search,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { Collapsible } from "radix-ui";
import { TOOL_LABELS } from "../api";
import { prettyOutput, text } from "../format";
import type { Step } from "../hooks/useAgent";

const ICONS: Record<string, LucideIcon> = {
  list_files: Folder,
  read_text_file: FileText,
  search_files: Search,
  get_workspace_summary: Folder,
  calculate: Calculator,
  create_folder: FolderPlus,
  move_file: FolderInput,
  write_note: NotebookPen,
  internet: Globe,
};

function note(step: Step): string | null {
  if (step.status === "waiting") return "Onayınızı bekliyor";
  if (step.status === "rejected") return "Reddettiniz";
  if (step.status === "error") return "Başarısız";
  if (step.dryRun) return "Yalnızca önizleme";
  return step.approved ? "Onayladınız" : null;
}

/** One quiet line per tool call; details open on demand. */
export function StepRow({ step }: { step: Step }) {
  const Icon = step.status === "running" ? LoaderCircle : step.status === "error" ? CircleAlert : (ICONS[step.name] ?? Wrench);
  const args = Object.entries(step.args).filter(([k]) => k !== "dry_run");
  const main = args.length > 0 && args[0][1] !== "." ? text(args[0][1]) : null;
  const status = note(step);

  return (
    <Collapsible.Root>
      <Collapsible.Trigger className="group flex min-h-8 w-full items-center gap-2.5 rounded-md text-left text-sm text-ink-muted transition-colors hover:text-ink">
        <Icon
          size={15}
          aria-hidden="true"
          className={clsx("shrink-0", step.status === "running" && "animate-spin", step.status === "error" && "text-critical")}
        />
        <span className="shrink-0">{TOOL_LABELS[step.name] ?? step.name}</span>
        {main && <span className="min-w-0 truncate text-ink-soft">{main}</span>}
        {status && <span className={clsx("shrink-0", step.status === "error" && "text-critical")}>· {status}</span>}
        <ChevronRight size={14} aria-hidden="true" className="shrink-0 transition-transform group-data-[state=open]:rotate-90" />
      </Collapsible.Trigger>
      <Collapsible.Content className="mb-2 ml-[7px] border-l border-line pl-4 text-[13px]">
        <dl className="space-y-1 py-1">
          {args.map(([k, v]) => (
            <div key={k} className="flex gap-3">
              <dt className="shrink-0 text-ink-muted">{k}</dt>
              <dd className="min-w-0 whitespace-pre-wrap wrap-anywhere">{text(v)}</dd>
            </div>
          ))}
        </dl>
        {step.output && (
          <pre className="max-h-64 overflow-auto rounded-lg bg-subtle p-3 font-mono text-xs whitespace-pre-wrap wrap-anywhere">
            {prettyOutput(step.output)}
          </pre>
        )}
      </Collapsible.Content>
    </Collapsible.Root>
  );
}
