"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, CheckCircle, Key, ShieldCheck } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { isPreviewMode, requestOtp, verifyOtp } from "@/lib/api";

type Mode = "login" | "register";

export default function AuthPage() {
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
  const [otpCode, setOtpCode] = useState("");
  const [debugOtp, setDebugOtp] = useState<string | null>(null);
  const [otpVerified, setOtpVerified] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSendOtp() {
    setError(null);
    setBusy(true);
    try {
      const res = await requestOtp(email, "register");
      setDebugOtp(res.debug_otp ?? null);
      setOtpVerified(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not request OTP");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOtp() {
    setError(null);
    setBusy(true);
    try {
      const ok = await verifyOtp(email, otpCode, "register");
      setOtpVerified(ok);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify OTP");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") {
        await login(identifier, password);
      } else {
        await register({
          full_name: fullName,
          email,
          phone,
          password,
          role,
          dietary_preference: "veg",
        });
      }
      router.push("/account");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <div className="flex items-center gap-3">
          <Link
            href="/account"
            aria-label="Back to account"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface text-ink shadow-warm-sm hover:border-border-strong"
          >
            <ArrowLeft size={19} weight="bold" aria-hidden="true" />
          </Link>
          <BrandLogo compact />
        </div>
        <DesktopNav />
      </header>

      <main className="mx-auto mt-6 max-w-md rounded-3xl border border-border bg-surface p-6 shadow-warm-md">
        <div className="flex items-center gap-2 text-terracotta">
          <ShieldCheck size={22} weight="fill" aria-hidden="true" />
          <h1 className="font-serif text-2xl font-semibold text-ink-display">
            {mode === "login" ? "Sign in to NearBite" : "Create an account"}
          </h1>
        </div>
        <p className="mt-1 text-xs text-ink-muted">
          Role-based access for Customers and Mess Owners (Regional Admins are provisioned via CLI).
        </p>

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
              className={`rounded-xl py-2 text-xs font-bold capitalize transition-colors ${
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
                <div className="mt-1 flex gap-2">
                  <input
                    id="reg-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      setOtpVerified(false);
                    }}
                    className="w-full rounded-xl border border-border bg-canvas px-3 py-2.5 text-sm text-ink focus:border-terracotta focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={busy || preview || !email}
                    onClick={() => void handleSendOtp()}
                    className="shrink-0 rounded-xl border border-terracotta-border bg-terracotta-soft px-3 text-xs font-bold text-terracotta disabled:opacity-50"
                  >
                    Send OTP
                  </button>
                </div>
              </div>
              <div className="flex gap-2">
                <div className="flex-1">
                  <label htmlFor="reg-otp" className="sr-only">
                    OTP Code
                  </label>
                  <input
                    id="reg-otp"
                    type="text"
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    placeholder="6-digit OTP"
                    className="w-full rounded-xl border border-border bg-canvas px-3 py-2 text-sm font-mono text-ink focus:border-terracotta focus:outline-none"
                  />
                </div>
                <button
                  type="button"
                  disabled={busy || preview || !otpCode || !email}
                  onClick={() => void handleVerifyOtp()}
                  className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-border bg-surface px-3 text-xs font-bold text-ink disabled:opacity-50"
                >
                  {otpVerified ? (
                    <>
                      <CheckCircle size={15} weight="fill" className="text-veg" aria-hidden="true" />
                      Verified
                    </>
                  ) : (
                    <>
                      <Key size={15} aria-hidden="true" />
                      Verify
                    </>
                  )}
                </button>
              </div>
              {debugOtp && (
                <p className="rounded-xl bg-surface-warm px-3 py-1.5 text-[11px] font-mono text-ink-display">
                  Dev OTP: <strong>{debugOtp}</strong>
                </p>
              )}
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
            disabled={busy || preview || (mode === "register" && !otpVerified)}
            className="w-full rounded-full bg-terracotta py-3 text-sm font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark disabled:opacity-50"
          >
            {busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>
      </main>
    </div>
  );
}
