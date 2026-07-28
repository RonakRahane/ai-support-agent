"use client";

import { useSignUp, useClerk } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useState, useEffect, useCallback, useRef } from "react";
import { Loader2, AtSign, ArrowRight, Sparkles, AlertCircle } from '../../../components/glyphs';
import Link from "next/link";

export default function ContinuePage() {
  const clerk = useClerk();
  const { signUp } = useSignUp();
  const router = useRouter();
  const hasRun = useRef(false);

  const [autoAttempting, setAutoAttempting] = useState(true);
  const [manualUsername, setManualUsername] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [attemptCount, setAttemptCount] = useState(0);

  useEffect(() => {
    if (signUp?.status === "complete") {
      signUp.finalize({
        navigate: async ({ session, decorateUrl }) => {
          if (session?.currentTask) return;
          const url = decorateUrl("/");
          url.startsWith("http") ? (window.location.href = url) : router.push(url);
        },
      });
    }
  }, [signUp?.status, router, signUp]);

  const generateUsername = useCallback((attempt: number): string => {
    if (!signUp) return "";
    const firstName = signUp.firstName?.toLowerCase().replace(/[^a-z0-9]/g, "") || "";
    const lastName = signUp.lastName?.toLowerCase().replace(/[^a-z0-9]/g, "") || "";
    const emailPrefix = signUp.emailAddress?.split("@")[0]?.toLowerCase().replace(/[^a-z0-9]/g, "") || "";
    const suffix = attempt > 0 ? Math.floor(Math.random() * 9000 + 1000).toString() : "";

    switch (attempt) {
      case 0: return (firstName && lastName) ? `${firstName}.${lastName}` : firstName || emailPrefix;
      case 1: return (firstName && lastName) ? `${firstName}${lastName}` : `${emailPrefix}${suffix}`;
      case 2: return `${firstName || emailPrefix}${suffix}`;
      case 3: return `${emailPrefix}${suffix}`;
      default: return `user${Date.now().toString(36)}`;
    }
  }, [signUp]);

  useEffect(() => {
    if (!signUp || !autoAttempting || hasRun.current) return;
    if (signUp.status !== "missing_requirements") {
      setAutoAttempting(false);
      return;
    }
    hasRun.current = true;

    const tryAutoUsername = async () => {
      const MAX_ATTEMPTS = 5;
      for (let i = 0; i < MAX_ATTEMPTS; i++) {
        setAttemptCount(i + 1);
        const candidate = generateUsername(i);
        if (!candidate) continue;

        try {
          await clerk.client.signUp.update({ username: candidate });
          if (clerk.client.signUp.status === "complete") {
            await clerk.setActive({
              session: clerk.client.signUp.createdSessionId,
              navigate: async ({ session, decorateUrl }: any) => {
                if (session?.currentTask) return;
                const url = decorateUrl("/");
                url.startsWith("http") ? (window.location.href = url) : router.push(url);
              },
            });
            return;
          } else if (clerk.client.signUp.status === "missing_requirements") {
             break;
          }
        } catch (err: any) {
          if (err instanceof SyntaxError || err.message?.includes("Unexpected end of JSON input")) {
            await new Promise((resolve) => setTimeout(resolve, 1500));
            break;
          }
          if (err?.errors?.[0]) {
            const code = err.errors[0].code;
            if (code === "form_identifier_exists" || code === "form_username_invalid_character" || code === "form_param_value_invalid") continue;
          }
          break;
        }
      }
      setAutoAttempting(false);
      setManualUsername(generateUsername(0));
    };
    tryAutoUsername();
  }, [signUp, autoAttempting, generateUsername, router, clerk]);

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!signUp) return;
    setLoading(true);
    setError("");
    try {
      await clerk.client.signUp.update({ username: manualUsername });
      if (clerk.client.signUp.status === "complete") {
        await clerk.setActive({
          session: clerk.client.signUp.createdSessionId,
          navigate: async ({ session, decorateUrl }: any) => {
            if (session?.currentTask) return;
            const url = decorateUrl("/");
            url.startsWith("http") ? (window.location.href = url) : router.push(url);
          },
        });
      } else if (clerk.client.signUp.status !== "missing_requirements") {
        setError(`Sign-up could not be completed. Status: ${clerk.client.signUp.status}`);
        setLoading(false);
      } else {
        const missingFieldsNames = clerk.client.signUp.missingFields?.join(", ") || "unknown fields";
        setError(`Additional information required: ${missingFieldsNames}`);
        setLoading(false);
      }
    } catch (err: any) {
      if (err instanceof SyntaxError || err.message?.includes("Unexpected end of JSON input")) {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        setError("That username is not available.");
        setLoading(false);
        return;
      }
      setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "That username is not available or invalid.");
      setLoading(false);
    }
  };

  if (signUp && signUp.status !== "missing_requirements" && signUp.status !== "complete" && !autoAttempting) {
    return (
      <div className="animate-fade-in flex flex-col items-center justify-center py-16">
        <div className="p-4 rounded-2xl bg-red-500/10 mb-6"><AlertCircle className="w-6 h-6 text-red-400" /></div>
        <h2 className="text-lg font-semibold text-foreground mb-2">No sign-up in progress</h2>
        <p className="text-sm text-muted mb-6 text-center max-w-sm">It looks like there&apos;s no pending sign-up to continue. Please start over.</p>
        <div className="flex items-center gap-3">
          <Link href="/sign-in" className="px-4 py-2 text-sm font-medium rounded-lg border border-ghost text-foreground hover:bg-surface-hover transition-colors">Sign in</Link>
          <Link href="/sign-up" className="px-4 py-2 text-sm font-medium rounded-lg bg-foreground text-base hover:opacity-90 transition-opacity">Create account</Link>
        </div>
        <div id="clerk-captcha" className="mt-4" />
      </div>
    );
  }

  if (autoAttempting) {
    return (
      <div className="animate-fade-in flex flex-col items-center justify-center py-16">
        <div className="p-4 rounded-2xl bg-primary/10 mb-6"><Sparkles className="w-6 h-6 text-primary animate-pulse" /></div>
        <h2 className="text-lg font-semibold text-foreground mb-2">Setting up your profile...</h2>
        <p className="text-sm text-muted mb-4">Generating a unique username for you.</p>
        <div className="flex items-center gap-2 text-xs text-muted/50"><Loader2 className="w-3 h-3 animate-spin" /> Attempt {attemptCount} of 5</div>
        <div id="clerk-captcha" className="mt-4" />
      </div>
    );
  }

  return (
    <div className="animate-fade-in">
      <div className="flex items-center gap-3 mb-2">
        <div className="p-2.5 rounded-xl bg-primary/10"><AtSign className="w-5 h-5 text-primary" /></div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Choose a username</h1>
      </div>
      <p className="text-sm text-muted mb-8">We couldn&apos;t auto-generate one. Pick a unique username to finish setup.</p>
      {error && <div className="auth-error mb-4"><p>{error}</p></div>}
      <form onSubmit={handleManualSubmit} className="space-y-4">
        <div>
          <label htmlFor="continue-username" className="auth-label">Username</label>
          <div className="auth-input-wrapper">
            <AtSign className="auth-input-icon" />
            <input id="continue-username" type="text" value={manualUsername} onChange={(e) => setManualUsername(e.target.value.toLowerCase().replace(/[^a-z0-9_.-]/g, ""))} placeholder="your-username" required className="auth-input" autoFocus />
          </div>
        </div>
        <button type="submit" disabled={loading || !manualUsername} className="auth-submit-btn">
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><span>Continue</span><ArrowRight className="w-4 h-4 ml-1" /></>}
        </button>
      </form>
      <div id="clerk-captcha" className="mt-4" />
    </div>
  );
}
