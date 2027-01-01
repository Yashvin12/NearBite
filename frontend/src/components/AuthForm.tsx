"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { isPreviewMode } from "@/lib/api";
import type { UserRole } from "@/types/auth";

type Mode = "login" | "register";

const ROLE_DESTINATION: Record<UserRole, string> = {
  customer: "/",
  owner: "/owner",
  admin: "/admin",
};

export function AuthForm() {
  const router = useRouter();
  const { login, register } = useAuth();
  const preview = isPreviewMode();

  const [mode, setMode] = useState<Mode>("login");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<"customer" | "owner">("customer");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const signedInUser =
        mode === "login"
          ? await login(identifier, password)
          : await register({
              full_name: fullName,
              email,
              phone,
              password,
              role,
              dietary_preference: "veg",
            });
      router.push(ROLE_DESTINATION[signedInUser.role]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {preview && (
        <div className="mt-4 rounded-2xl border border-terracotta-border bg-terracotta-soft px-3.5 py-2.5 text-xs text-ink-display">
          <span className="font-bold">Preview mode:</span> set{" "}
          <code className="font-mono font-semibold">NEXT_PUBLIC_API_URL</code> to connect to the FastAPI backend.
        </div>
      )}

      <div className="mt-5 grid grid-cols-2 gap-1 rounded-2xl bg-surface-warm p-1">
        {(["login", "register"] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => {
              setMode(tab);
              setError(null);
            }}
            className={`rounded-xl py-2 text-xs font-bold transition-colors ${
              mode === tab
                ? "bg-surface text-terracotta shadow-warm-sm"
                : "text-ink-muted hover:text-ink"
            }`}
          >
            {tab === "login" ? "Sign in" : "Register"}
          </button>
        ))}
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-3.5">
        {mode === "login" ? (
          <>
            <div>
              <label htmlFor="auth-identifier" className="block text-xs font-semibold text-ink">
                Email or Phone
              </label>
              <input
                id="auth-identifier"
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="customer@nearbite.dev"
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="auth-password" className="block text-xs font-semibold text-ink">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
          </>
        ) : (
          <>
            <div>
              <label htmlFor="reg-name" className="block text-xs font-semibold text-ink">
                Full Name
              </label>
              <input
                id="reg-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-email" className="block text-xs font-semibold text-ink">
                Email
              </label>
              <input
                id="reg-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-phone" className="block text-xs font-semibold text-ink">
                Phone
              </label>
              <input
                id="reg-phone"
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+919823000111"
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="reg-role" className="block text-xs font-semibold text-ink">
                Role
              </label>
              <select
                id="reg-role"
                value={role}
                onChange={(e) => setRole(e.target.value as "customer" | "owner")}
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              >
                <option value="customer">Customer</option>
                <option value="owner">Mess Owner</option>
              </select>
            </div>
            <div>
              <label htmlFor="reg-password" className="block text-xs font-semibold text-ink">
                Password (min 8 chars)
              </label>
              <input
                id="reg-password"
                type="password"
                minLength={8}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
              />
            </div>
          </>
        )}

        {error && (
          <p role="alert" className="rounded-xl bg-terracotta-soft px-3 py-2 text-xs font-semibold text-terracotta">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={busy || preview}
          className="w-full rounded-full bg-terracotta py-3 text-sm font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark disabled:opacity-50"
        >
          {busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}
        </button>
      </form>
    </>
  );
}
