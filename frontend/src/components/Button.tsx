import type { ButtonHTMLAttributes } from "react";

const VARIANTS = {
  primary: "bg-ink text-paper hover:opacity-90",
  accent: "bg-accent text-white hover:bg-accent-hover",
  secondary: "border border-ink text-ink hover:bg-ink hover:text-paper",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant: keyof typeof VARIANTS;
}

export default function Button({ variant, disabled, className = "", ...rest }: Props) {
  const state = disabled
    ? "bg-line text-muted cursor-not-allowed"
    : `${VARIANTS[variant]} cursor-pointer`;
  return (
    <button
      disabled={disabled}
      className={`px-4 py-2 rounded-lg font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${state} ${className}`}
      {...rest}
    />
  );
}
