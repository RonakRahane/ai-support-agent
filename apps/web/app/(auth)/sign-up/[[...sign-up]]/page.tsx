"use client";

// Nothing is created until the Terms box is ticked; the acceptance is stored on the account.

import { useState, useEffect } from "react";
import { useSignUp, useAuth, useClerk } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Eye, EyeOff, Mail, Lock, User, AtSign, Loader2, ArrowRight, ShieldCheck } from '../../../components/glyphs';
import { LegalConsent } from '../../../components/LegalConsent';
import { PENDING_ACCEPTANCE_KEY, acceptanceRecord } from '../../../lib/legal';

const CONSENT_REQUIRED = "Tick the box to agree to the Terms of Service and Privacy Policy first.";

export default function SignUpPage() {
  const clerk = useClerk();
  const { signUp } = useSignUp();
  const { isSignedIn } = useAuth();
  const router = useRouter();

  useEffect(() => { if (isSignedIn) router.push("/"); }, [isSignedIn, router]);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [ssoLoading, setSsoLoading] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [code, setCode] = useState("");
  const [verifyError, setVerifyError] = useState("");
  const [verifyLoading, setVerifyLoading] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [consentError, setConsentError] = useState("");

  const requireConsent = (): boolean => {
    if (agreed) return true;
    setConsentError(CONSENT_REQUIRED);
    document.getElementById("signup-consent")?.focus();
    return false;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!signUp || !requireConsent()) return;
    setLoading(true);
    setError("");
    try {
      const { error: pwError } = await signUp.password({
        emailAddress: email, password, username, firstName, lastName,
        legalAccepted: true,
        unsafeMetadata: { legal: acceptanceRecord() },
      });
      if (pwError) { setError(pwError.longMessage || pwError.message || "Sign-up failed."); setLoading(false); return; }
      await signUp.verifications.sendEmailCode();
      setVerifying(true);
    } catch (err: any) {
      setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || err?.message || "Something went wrong.");
    } finally { setLoading(false); }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!signUp) return;
    setVerifyLoading(true);
    setVerifyError("");
    try {
      await signUp.verifications.verifyEmailCode({ code });
      if (signUp.status === "complete") {
        await signUp.finalize({
          navigate: async ({ session, decorateUrl }) => {
            if (session?.currentTask) return;
            const url = decorateUrl("/");
            url.startsWith("http") ? (window.location.href = url) : router.push(url);
          },
        });
      } else {
        setVerifyError("Verification incomplete. Additional information may be required.");
      }
    } catch (err: any) {
      setVerifyError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "Invalid verification code.");
    } finally { setVerifyLoading(false); }
  };

  const handleSSO = async (strategy: "oauth_google" | "oauth_apple") => {
    if (!requireConsent()) return;
    setSsoLoading(strategy);
    setError("");
    // A redirect cannot carry metadata, so the acceptance waits in this tab until the dashboard stores it.
    try { sessionStorage.setItem(PENDING_ACCEPTANCE_KEY, JSON.stringify(acceptanceRecord())); } catch { /* storage blocked: the dashboard asks again */ }
    try {
      await clerk.client.signUp.authenticateWithRedirect({ strategy, redirectUrl: "/sign-up/sso-callback", redirectUrlComplete: "/", legalAccepted: true });
    } catch (err: any) {
      setError(err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message || "SSO failed.");
      setSsoLoading(null);
    }
  };

  if (verifying) {
    return (
      <div className="animate-fade-in">
        <div className="flex items-center gap-3 mb-2">
          <div className="p-2.5 rounded-xl bg-primary/10"><ShieldCheck className="w-5 h-5 text-primary" /></div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Check your email</h1>
        </div>
        <p className="text-sm text-muted mb-8">We sent a verification code to <span className="text-foreground font-medium">{email}</span></p>
        {verifyError && <div className="auth-error mb-4"><p>{verifyError}</p></div>}
        <form onSubmit={handleVerify} className="space-y-4">
          <div>
            <label htmlFor="verify-code" className="auth-label">Verification code</label>
            <input id="verify-code" type="text" inputMode="numeric" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="Enter 6-digit code" required className="auth-input-standalone text-center tracking-[0.3em] text-lg font-semibold" autoFocus autoComplete="one-time-code" />
          </div>
          <button type="submit" disabled={verifyLoading || code.length < 6} className="auth-submit-btn">
            {verifyLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><span>Verify &amp; Continue</span><ArrowRight className="w-4 h-4 ml-1" /></>}
          </button>
        </form>
        <button type="button" onClick={() => setVerifying(false)} className="w-full text-center text-sm text-muted hover:text-foreground mt-4 transition-colors">← Back to sign up</button>
        <div id="clerk-captcha" className="mt-4" />
      </div>
    );
  }

  return (
    <div className="animate-fade-in">
      <h1 className="text-2xl font-bold tracking-tight text-foreground mb-1">Create your account</h1>
      <p className="text-sm text-muted mb-8">Get started with your account — free forever.</p>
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
      <form onSubmit={handleSubmit} className="space-y-3.5">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="signup-firstname" className="auth-label">First name</label>
            <div className="auth-input-wrapper"><User className="auth-input-icon" /><input id="signup-firstname" type="text" value={firstName} onChange={(e) => setFirstName(e.target.value)} placeholder="John" required className="auth-input" autoComplete="given-name" /></div>
          </div>
          <div>
            <label htmlFor="signup-lastname" className="auth-label">Last name</label>
            <div className="auth-input-wrapper"><input id="signup-lastname" type="text" value={lastName} onChange={(e) => setLastName(e.target.value)} placeholder="Doe" required className="auth-input" style={{ paddingLeft: "0.75rem" }} autoComplete="family-name" /></div>
          </div>
        </div>
        <div>
          <label htmlFor="signup-username" className="auth-label">Username</label>
          <div className="auth-input-wrapper"><AtSign className="auth-input-icon" /><input id="signup-username" type="text" value={username} onChange={(e) => setUsername(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, ""))} placeholder="johndoe" required className="auth-input" autoComplete="username" /></div>
        </div>
        <div>
          <label htmlFor="signup-email" className="auth-label">Email address</label>
          <div className="auth-input-wrapper"><Mail className="auth-input-icon" /><input id="signup-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" required className="auth-input" autoComplete="email" /></div>
        </div>
        <div>
          <label htmlFor="signup-password" className="auth-label">Password</label>
          <div className="auth-input-wrapper">
            <Lock className="auth-input-icon" />
            <input id="signup-password" type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Min 8 characters" required minLength={8} className="auth-input" autoComplete="new-password" />
            <button type="button" onClick={() => setShowPassword(!showPassword)} className="auth-eye-btn" aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>{showPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}</button>
          </div>
        </div>
        <div className="pt-1">
          <LegalConsent
            id="signup-consent"
            checked={agreed}
            onChange={(next) => { setAgreed(next); if (next) setConsentError(""); }}
            error={consentError}
          />
        </div>
        <div id="clerk-captcha" data-cl-theme="dark" />
        <button type="submit" disabled={loading || !email || !password || !firstName || !username} className="auth-submit-btn" style={{ marginTop: "1.25rem" }}>
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><span>Create account</span><ArrowRight className="w-4 h-4 ml-1" /></>}
        </button>
      </form>
      <p className="text-center text-sm text-muted mt-8">Already have an account?{" "}<Link href="/sign-in" className="auth-link">Sign in</Link></p>
    </div>
  );
}
