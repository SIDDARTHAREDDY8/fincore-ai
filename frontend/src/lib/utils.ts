import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number, currency = "USD"): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);
}

export function formatDate(dateStr: string): string {
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" }).format(new Date(dateStr));
}

export function getCategoryColor(category: string): string {
  const colors: Record<string, string> = {
    food_dining: "#f97316",
    shopping: "#8b5cf6",
    transportation: "#3b82f6",
    entertainment: "#ec4899",
    utilities: "#6b7280",
    healthcare: "#10b981",
    travel: "#f59e0b",
    income: "#22c55e",
    transfer: "#64748b",
    other: "#94a3b8",
  };
  return colors[category] || "#94a3b8";
}
