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

  useEffect(() => {
    (async () => {
      if (!clerk.loaded || hasRun.current) return;
      hasRun.current = true;
      try {
        if (signIn.status === "complete") {
          await signIn.finalize({ navigate: async ({ session, decorateUrl }) => {
            if (session?.currentTask) return;
            const url = decorateUrl("/");
            url.startsWith("http") ? (window.location.href = url) : router.push(url);
          }});
          return;
        }
        if (signUp.isTransferable) {
          await signIn.create({ transfer: true });
          if ((signIn.status as string) === "complete") {
            await signIn.finalize({ navigate: async ({ session, decorateUrl }) => {
              if (session?.currentTask) return;
              const url = decorateUrl("/");
              url.startsWith("http") ? (window.location.href = url) : router.push(url);
            }});
            return;
          }
        }
        router.push("/sign-in");
      } catch (err: any) {
        setError(err?.errors?.[0]?.longMessage || err?.message || "Authentication failed.");
      }
    })();
  }, [clerk, signIn, signUp]);

  if (error) {
    return (
      <div className="animate-fade-in flex flex-col items-center justify-center py-16">
        <div className="p-4 rounded-2xl bg-red-500/10 mb-6"><AlertCircle className="w-6 h-6 text-red-400" /></div>
        <h2 className="text-lg font-semibold text-foreground mb-2">Authentication failed</h2>
        <p className="text-sm text-muted mb-6 text-center max-w-sm">{error}</p>
        <Link href="/sign-in" className="px-4 py-2 text-sm font-medium rounded-lg border border-ghost text-foreground hover:bg-surface-hover transition-colors">Back to Sign in</Link>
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
