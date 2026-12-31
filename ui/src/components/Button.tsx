import clsx from "clsx";
import type { ComponentProps } from "react";

const VARIANTS = {
  primary: "bg-ink text-canvas hover:bg-ink-soft",
  outline: "border border-line-strong bg-surface text-ink hover:bg-subtle",
  ghost: "text-ink-soft hover:bg-subtle hover:text-ink",
};

interface Props extends ComponentProps<"button"> {
  variant?: keyof typeof VARIANTS;
  size?: "sm" | "md" | "icon";
}

export function Button({ variant = "ghost", size = "sm", className, type = "button", ...rest }: Props) {
  return (
    <button
      type={type}
      className={clsx(
        "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-medium transition-colors",
        "disabled:pointer-events-none disabled:opacity-40",
        size === "sm" && "h-9 px-3 text-sm",
        size === "md" && "h-10 px-4 text-sm max-sm:h-11",
        size === "icon" && "size-9",
        VARIANTS[variant],
        className,
      )}
      {...rest}
    />
  );
}
