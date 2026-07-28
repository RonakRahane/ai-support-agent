"use client";

import { useState, useEffect } from "react";
import { useSignIn, useAuth, useClerk } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Eye, EyeOff, Mail, Lock, Loader2, ArrowRight } from '../../../components/glyphs';
import { PRIVACY_PATH, TERMS_PATH } from '../../../lib/legal';

export default function SignInPage() {
  const clerk = useClerk();
  const { signIn } = useSignIn();
  const { isSignedIn } = useAuth();
  const router = useRouter();

  useEffect(() => { if (isSignedIn) router.push("/"); }, [isSignedIn, router]);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [ssoLoading, setSsoLoading] = useState<string | null>(null);

  // Clerk can answer a correct password with needs_second_factor, so this step collects the code.
  type SecondFactor = "email_code" | "phone_code" | "totp" | "backup_code";
  const [secondFactor, setSecondFactor] = useState<SecondFactor | null>(null);
  const [code, setCode] = useState("");
  const [codeError, setCodeError] = useState("");
  const [codeLoading, setCodeLoading] = useState(false);

  const finish = async () => {
    const finalizeResult = await signIn.finalize({
      navigate: async ({ session, decorateUrl }) => {
        if (session?.currentTask) return;
        const url = decorateUrl("/");
        url.startsWith("http") ? (window.location.href = url) : router.push(url);
      },
    });
    return finalizeResult.error ? (finalizeResult.error.longMessage || finalizeResult.error.message) : "";
  };

  const startSecondFactor = async (): Promise<string> => {
    const offered = (clerk.client.signIn.supportedSecondFactors ?? []).map((f) => f.strategy as string);
    const strategy = (["totp", "email_code", "phone_code", "backup_code"] as SecondFactor[]).find((s) => offered.includes(s));
    if (!strategy) {
      return "This account needs a second step to sign in that this page cannot complete. Sign in with Google or Apple instead.";
    }
    if (strategy === "email_code") {
      const { error } = await signIn.mfa.sendEmailCode();
      if (error) return error.longMessage || error.message;
    }
    if (strategy === "phone_code") {
      const { error } = await signIn.mfa.sendPhoneCode();
      if (error) return error.longMessage || error.message;
    }
    setCode("");
    setCodeError("");
    setSecondFactor(strategy);
    return "";
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!signIn) return;
    setLoading(true);
    setError("");
    try {
      const createResult = await signIn.create({ identifier: email });
      if (createResult.error) {
        setError(createResult.error.longMessage || createResult.error.message);
        setLoading(false);
        return;
      }
      const passwordResult = await signIn.password({ password });
      if (passwordResult.error) {
        setError(passwordResult.error.longMessage || passwordResult.error.message);
        setLoading(false);
        return;
      }
      if (signIn.status === "complete") {
        const problem = await finish();
        if (problem) { setError(problem); setLoading(false); }
        return;
      }
      if (signIn.status === "needs_second_factor") {
        const problem = await startSecondFactor();
        if (problem) setError(problem);
        setLoading(false);
        return;
      }
      setError(`Sign-in did not complete (${signIn.status ?? "unknown state"}). Try again, or sign in with Google or Apple.`);
    } catch (err: any) {
      setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "Invalid email or password.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!signIn || !secondFactor) return;
    setCodeLoading(true);
    setCodeError("");
    try {
      const verify =
        secondFactor === "totp" ? signIn.mfa.verifyTOTP
        : secondFactor === "email_code" ? signIn.mfa.verifyEmailCode
        : secondFactor === "phone_code" ? signIn.mfa.verifyPhoneCode
        : signIn.mfa.verifyBackupCode;
      const { error: verifyError } = await verify({ code });
      if (verifyError) {
        setCodeError(verifyError.longMessage || verifyError.message);
        return;
      }
      if (signIn.status === "complete") {
        const problem = await finish();
        if (problem) setCodeError(problem);
      } else {
        setCodeError(`That code was accepted but sign-in is still not complete (${signIn.status ?? "unknown state"}).`);
      }
    } catch (err: any) {
      setCodeError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "That code did not work. Check it and try again.");
    } finally {
      setCodeLoading(false);
    }
  };

  const handleSSO = async (strategy: "oauth_google" | "oauth_apple") => {
    setSsoLoading(strategy);
    setError("");
    try {
      await clerk.client.signIn.authenticateWithRedirect({ strategy, redirectUrl: "/sign-in/sso-callback", redirectUrlComplete: "/" });
    } catch (err: any) {
      setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "SSO failed.");
      setSsoLoading(null);
    }
  };

  if (secondFactor) {
    const prompt =
      secondFactor === "totp" ? "Enter the code from your authenticator app."
      : secondFactor === "backup_code" ? "Enter one of your backup codes."
      : secondFactor === "phone_code" ? "We sent a code to your phone."
      : <>We sent a code to <span className="text-foreground font-medium">{email}</span>.</>;
    return (
      <div className="animate-fade-in">
        <h1 className="text-2xl font-bold tracking-tight text-foreground mb-1">One more step</h1>
        <p className="text-sm text-muted mb-8">{prompt}</p>
        {codeError && <div className="auth-error mb-4"><p>{codeError}</p></div>}
        <form onSubmit={handleVerify} className="space-y-4">
          <div>
            <label htmlFor="signin-code" className="auth-label">Verification code</label>
            <input id="signin-code" type="text" inputMode="numeric" value={code} onChange={(e) => setCode(e.target.value.replace(/\s/g, "").slice(0, 12))} placeholder="Enter the code" required className="auth-input-standalone text-center tracking-[0.3em] text-lg font-semibold" autoFocus autoComplete="one-time-code" />
          </div>
          <button type="submit" disabled={codeLoading || code.length < 6} className="auth-submit-btn">
            {codeLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><span>Verify &amp; Continue</span><ArrowRight className="w-4 h-4 ml-1" /></>}
          </button>
        </form>
        <button type="button" onClick={() => { setSecondFactor(null); setCode(""); setCodeError(""); }} className="w-full text-center text-sm text-muted hover:text-foreground mt-4 transition-colors">← Back to sign in</button>
      </div>
    );
  }

  return (
    <div className="animate-fade-in">
      <h1 className="text-2xl font-bold tracking-tight text-foreground mb-1">Welcome back</h1>
      <p className="text-sm text-muted mb-8">Sign in to your account to continue.</p>
      <div className="grid grid-cols-2 gap-3 mb-6">
        <button type="button" onClick={() => handleSSO("oauth_google")} disabled={!!ssoLoading} className="auth-sso-btn group">
          {ssoLoading === "oauth_google" ? <Loader2 className="w-4 h-4 animate-spin" /> : <svg className="w-4 h-4" viewBox="0 0 24 24"><path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/></svg>}
          <span className="text-sm font-medium">Google</span>
        </button>
        <button type="button" onClick={() => handleSSO("oauth_apple")} disabled={!!ssoLoading} className="auth-sso-btn group">
          {ssoLoading === "oauth_apple" ? <Loader2 className="w-4 h-4 animate-spin" /> : <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor"><path d="M17.05 20.28c-.98.95-2.05.88-3.08.4-1.09-.5-2.08-.48-3.24 0-1.44.62-2.2.44-3.06-.4C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/></svg>}
          <span className="text-sm font-medium">Apple</span>
        </button>
      </div>
      <div className="auth-divider"><span>or continue with email</span></div>
      {error && <div className="auth-error mb-4"><p>{error}</p></div>}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="signin-email" className="auth-label">Email address</label>
          <div className="auth-input-wrapper">
            <Mail className="auth-input-icon" />
            <input id="signin-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" required className="auth-input" autoComplete="email" />
          </div>
        </div>
        <div>
          <label htmlFor="signin-password" className="auth-label">Password</label>
          <div className="auth-input-wrapper">
            <Lock className="auth-input-icon" />
            <input id="signin-password" type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" required className="auth-input" autoComplete="current-password" />
            <button type="button" onClick={() => setShowPassword(!showPassword)} className="auth-eye-btn" aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>{showPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}</button>
          </div>
        </div>
        <div id="clerk-captcha" data-cl-theme="dark" />
        <button type="submit" disabled={loading || !email || !password} className="auth-submit-btn">
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><span>Sign in</span><ArrowRight className="w-4 h-4 ml-1" /></>}
        </button>
      </form>
      <p className="text-center text-sm text-muted mt-8">Don&apos;t have an account?{" "}<Link href="/sign-up" className="auth-link">Create one</Link></p>
      <p className="text-center text-[12px] text-muted mt-3">
        <Link href={TERMS_PATH} className="hover:text-foreground transition-colors">Terms of Service</Link>
        <span className="mx-2" aria-hidden>·</span>
        <Link href={PRIVACY_PATH} className="hover:text-foreground transition-colors">Privacy Policy</Link>
      </p>
    </div>
  );
}
