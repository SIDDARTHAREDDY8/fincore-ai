import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  sub?: string;
  trend?: "up" | "down" | "neutral";
  className?: string;
}

export function StatCard({ label, value, sub, trend, className }: StatCardProps) {
  return (
    <div className={cn("stat-card", className)}>
      <p className="text-xs text-zinc-400 font-medium uppercase tracking-wider">{label}</p>
      <p className="text-2xl font-semibold text-zinc-900 tabular-nums mt-1">{value}</p>
      {sub && (
        <p className={cn("text-xs mt-0.5 font-medium", {
          "text-green-700": trend === "up",
          "text-red-600":   trend === "down",
          "text-zinc-400":  trend === "neutral" || !trend,
        })}>
          {sub}
        </p>
      )}
    </div>
  );
}
