"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";

const NAV = [
  { href: "/dashboard",    label: "Overview",      icon: "▤" },
  { href: "/accounts",     label: "Accounts",      icon: "⊟" },
  { href: "/transactions", label: "Transactions",  icon: "≡" },
  { href: "/advisor",      label: "AI Advisor",    icon: "◈" },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuthStore();

  const handleLogout = () => {
    logout();
    router.push("/login");
  };

  return (
    <aside className="w-56 shrink-0 h-screen sticky top-0 flex flex-col bg-white border-r border-zinc-200">
      {/* Logo */}
      <div className="px-5 py-5 border-b border-zinc-200">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 bg-zinc-900 flex items-center justify-center rounded-sm">
            <span className="text-white font-bold text-xs tracking-tight">FC</span>
          </div>
          <div>
            <span className="font-semibold text-zinc-900 text-sm">FinCore</span>
            <span className="text-zinc-400 text-sm"> AI</span>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-0.5">
        {NAV.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-2.5 px-3 py-2 rounded-sm text-sm transition-colors duration-100",
                active
                  ? "bg-zinc-900 text-white font-medium"
                  : "text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50"
              )}
            >
              <span className={cn("text-xs font-mono", active ? "text-white" : "text-zinc-400")}>
                {item.icon}
              </span>
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Stack info — shows the architecture visibly */}
      <div className="px-4 py-3 border-t border-zinc-100">
        <p className="text-xs text-zinc-400 font-mono leading-relaxed">
          FastAPI · PostgreSQL<br />
          Kafka · LangGraph · RAG<br />
          Claude claude-sonnet-4-5
        </p>
      </div>

      {/* User */}
      <div className="px-3 pb-3 border-t border-zinc-200 pt-3">
        <div className="flex items-center gap-2.5 px-2 py-2 mb-1">
          <div className="w-7 h-7 rounded-sm bg-zinc-100 border border-zinc-200 flex items-center justify-center shrink-0">
            <span className="text-zinc-700 font-semibold text-xs">
              {user?.full_name?.charAt(0).toUpperCase()}
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-zinc-900 truncate">{user?.full_name}</p>
            <p className="text-xs text-zinc-400 truncate">{user?.email}</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="w-full text-left px-2 py-1.5 text-xs text-zinc-400 hover:text-zinc-900 hover:bg-zinc-50 rounded-sm transition-colors"
        >
          Sign out
        </button>
      </div>
    </aside>
  );
}
