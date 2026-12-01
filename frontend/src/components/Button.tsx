import type { ButtonHTMLAttributes } from "react";

const COLORS = {
  blue: "bg-blue-600 hover:bg-blue-700",
  green: "bg-green-600 hover:bg-green-700",
  purple: "bg-purple-600 hover:bg-purple-700",
  yellow: "bg-yellow-500 hover:bg-yellow-600",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  color: keyof typeof COLORS;
}

export default function Button({ color, disabled, className = "", ...rest }: Props) {
  const state = disabled ? "bg-gray-400 cursor-not-allowed" : `${COLORS[color]} cursor-pointer`;
  return (
    <button
      disabled={disabled}
      className={`px-4 py-2 rounded transition text-white ${state} ${className}`}
      {...rest}
    />
  );
}
