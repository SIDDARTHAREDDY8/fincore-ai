"use client";

/**
 * OAuth callback page — receives token from the backend after Google OAuth.
 * URL: /auth/callback?token=JWT&refresh=REFRESH&name=Full+Name
 * Stores the token in Zustand + localStorage, then redirects to /dashboard.
 */

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuthStore } from "@/store/auth";
import { authApi } from "@/lib/api";

export default function OAuthCallbackPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const setAuth = useAuthStore((s) => s.setAuth);
  const [status, setStatus] = useState<"loading" | "error">("loading");

  useEffect(() => {
    const token = searchParams.get("token");
    const name = searchParams.get("name") ?? "";

    if (!token) {
      setStatus("error");
      setTimeout(() => router.push("/login?oauth_error=true"), 1500);
      return;
    }

    // Store the token immediately so authApi.me() picks it up
    localStorage.setItem("access_token", token);

    // Fetch the full user profile using the new token
    authApi.me()
      .then((res) => {
        setAuth(res.data, token);
        router.push("/dashboard");
      })
      .catch(() => {
        // Fallback: build a minimal user object from what Google gave us
        setAuth(
          { id: "", email: "", full_name: name, is_active: true },
          token
        );
        router.push("/dashboard");
      });
  }, [searchParams, setAuth, router]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-brand-900 via-brand-700 to-brand-500 flex items-center justify-center">
      <div className="card p-10 text-center max-w-sm w-full mx-4">
        <div className="inline-flex items-center gap-2 mb-6">
          <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
            <span className="text-white font-bold text-lg">F</span>
          </div>
          <span className="text-2xl font-bold text-slate-900 dark:text-white">FinCore AI</span>
        </div>

        {status === "loading" ? (
          <>
            <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
            <p className="text-slate-600 text-sm">Signing you in with Google…</p>
          </>
        ) : (
          <>
            <div className="w-8 h-8 text-red-500 mx-auto mb-4">✕</div>
            <p className="text-red-600 text-sm">Sign-in failed. Redirecting…</p>
          </>
        )}
      </div>
    </div>
  );
}
