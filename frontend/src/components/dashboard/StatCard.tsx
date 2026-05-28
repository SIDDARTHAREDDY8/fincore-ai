import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  change?: string;
  changeType?: "positive" | "negative" | "neutral";
  icon?: React.ReactNode;
  className?: string;
}

export function StatCard({ label, value, change, changeType = "neutral", icon, className }: StatCardProps) {
  return (
    <div className={cn("stat-card", className)}>
      <div className="flex items-start justify-between">
        <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{label}</span>
        {icon && (
          <div className="w-9 h-9 bg-brand-50 dark:bg-brand-900/30 rounded-lg flex items-center justify-center text-brand-600">
            {icon}
          </div>
        )}
      </div>
      <div className="mt-2">
        <span className="text-2xl font-bold text-slate-900 dark:text-white">{value}</span>
        {change && (
          <span className={cn("ml-2 text-sm font-medium", {
            "text-emerald-600 dark:text-emerald-400": changeType === "positive",
            "text-red-500 dark:text-red-400": changeType === "negative",
            "text-slate-500": changeType === "neutral",
          })}>
            {change}
          </span>
        )}
      </div>
    </div>
  );
}
