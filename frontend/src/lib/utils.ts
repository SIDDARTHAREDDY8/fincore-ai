import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number, currency = "USD"): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);
}

export function formatDate(dateStr: string): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(dateStr));
}

// Muted, professional palette — readable in monochrome context
export function getCategoryColor(category: string): string {
  const colors: Record<string, string> = {
    food_dining:    "#18181b",   // zinc-900
    shopping:       "#3f3f46",   // zinc-700
    transportation: "#71717a",   // zinc-500
    entertainment:  "#a1a1aa",   // zinc-400
    utilities:      "#d4d4d8",   // zinc-300
    healthcare:     "#292524",   // stone-800
    travel:         "#57534e",   // stone-600
    income:         "#16a34a",   // green-600
    transfer:       "#9ca3af",   // gray-400
    other:          "#e4e4e7",   // zinc-200
  };
  return colors[category] || "#a1a1aa";
}

// Human-readable category label
export function formatCategory(category: string): string {
  return category.replace(/_/g, " ");
}
