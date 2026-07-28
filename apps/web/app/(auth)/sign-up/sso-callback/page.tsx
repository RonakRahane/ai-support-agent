"use client";

import { useClerk, useSignIn, useSignUp } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Loader2, AlertCircle } from '../../../components/glyphs';
import Link from "next/link";

export default function SSOCallbackPage() {
  const clerk = useClerk();
  const { signIn } = useSignIn();
  const { signUp } = useSignUp();
  const router = useRouter();
  const hasRun = useRef(false);
  const [error, setError] = useState("");

  const nav = (path: string) => router.push(path);

  const finalizeSignIn = async () => {
    await signIn.finalize({ navigate: async ({ session, decorateUrl }) => {
      if (session?.currentTask) return;
      const url = decorateUrl("/");
      url.startsWith("http") ? (window.location.href = url) : router.push(url);
    }});
  };

  const finalizeSignUp = async () => {
    await signUp.finalize({ navigate: async ({ session, decorateUrl }) => {
      if (session?.currentTask) return;
      const url = decorateUrl("/");
      url.startsWith("http") ? (window.location.href = url) : router.push(url);
    }});
  };

  useEffect(() => {
    (async () => {
      if (!clerk.loaded || hasRun.current) return;
      hasRun.current = true;
      try {
        if (signIn.status === "complete") { await finalizeSignIn(); return; }
        if (signUp.isTransferable) {
          await signIn.create({ transfer: true });
          if ((signIn.status as string) === "complete") { await finalizeSignIn(); return; }
          return nav("/sign-in");
        }
        if (signIn.status === "needs_first_factor" && !signIn.supportedFirstFactors?.every((f: any) => f.strategy === "enterprise_sso")) return nav("/sign-in");
        if (signIn.isTransferable) {
          await signUp.create({ transfer: true });
          if (signUp.status === "complete") { await finalizeSignUp(); return; }
          return nav("/sign-up/continue");
        }
        if (signUp.status === "complete") { await finalizeSignUp(); return; }
        if (signUp.status === "missing_requirements") return nav("/sign-up/continue");
        if (signIn.status === "needs_second_factor" || signIn.status === "needs_new_password") return nav("/sign-in");
        if (signIn.existingSession || signUp.existingSession) {
          const sid = signIn.existingSession?.sessionId || signUp.existingSession?.sessionId;
          if (sid) { await clerk.setActive({ session: sid, navigate: async ({ session, decorateUrl }: any) => { if (session?.currentTask) return; const url = decorateUrl("/"); url.startsWith("http") ? (window.location.href = url) : router.push(url); }}); return; }
        }
        setError("Could not complete authentication. Please try again.");
      } catch (err: any) {
        setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || err?.message || "Authentication failed.");
      }
    })();
  }, [clerk, signIn, signUp]);

  if (error) {
    return (
      <div className="animate-fade-in flex flex-col items-center justify-center py-16">
        <div className="p-4 rounded-2xl bg-red-500/10 mb-6"><AlertCircle className="w-6 h-6 text-red-400" /></div>
        <h2 className="text-lg font-semibold text-foreground mb-2">Authentication failed</h2>
        <p className="text-sm text-muted mb-6 text-center max-w-sm">{error}</p>
        <div className="flex items-center gap-3">
          <Link href="/sign-in" className="px-4 py-2 text-sm font-medium rounded-lg border border-ghost text-foreground hover:bg-surface-hover transition-colors">Back to Sign in</Link>
          <Link href="/sign-up" className="px-4 py-2 text-sm font-medium rounded-lg bg-foreground text-base hover:opacity-90 transition-opacity">Create account</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="animate-fade-in flex flex-col items-center justify-center py-16">
      <div className="p-4 rounded-2xl bg-primary/10 mb-6"><Loader2 className="w-6 h-6 text-primary animate-spin" /></div>
      <h2 className="text-lg font-semibold text-foreground mb-2">Completing sign in...</h2>
      <p className="text-sm text-muted">Please wait while we verify your account.</p>
      <div id="clerk-captcha" />
    </div>
  );
}
