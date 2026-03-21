'use client';

import * as React from 'react';
import { useSignIn } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import Link from 'next/link';

export default function SignInPage() {
    const { isLoaded, signIn, setActive } = useSignIn();
    const [email, setEmail] = React.useState('');
    const [password, setPassword] = React.useState('');
    const [code, setCode] = React.useState('');
    const [showEmailCode, setShowEmailCode] = React.useState(false);
    const [error, setError] = React.useState<string | null>(null);
    const [loading, setLoading] = React.useState(false);
    const router = useRouter();

    /** Extract a user-friendly error message from Clerk errors */
    const getErrorMessage = (err: unknown, fallback: string): string => {
        if (err && typeof err === 'object') {
            if ('errors' in err) {
                const clerkErrors = (err as { errors: Array<{ message: string; code?: string; longMessage?: string }> }).errors;
                if (clerkErrors.length > 0) {
                    return clerkErrors[0]?.longMessage || clerkErrors[0]?.message || fallback;
                }
            }
            if ('message' in err && typeof (err as any).message === 'string') {
                return (err as any).message;
            }
        }
        return fallback;
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);
        if (!isLoaded || !signIn) return;
        setLoading(true);

        try {
            const result = await signIn.create({
                identifier: email.trim(),
                password,
            });

            if (result.status === 'complete') {
                await setActive({ session: result.createdSessionId });
                router.push('/');
            } else if (result.status === 'needs_second_factor') {
                const emailCodeFactor = result.supportedSecondFactors?.find(
                    (f) => (f.strategy as any) === 'email_code'
                );
                if (emailCodeFactor && 'emailAddressId' in emailCodeFactor) {
                    await (signIn.prepareSecondFactor as any)({
                        strategy: 'email_code' as any,
                        emailAddressId: (emailCodeFactor as any).emailAddressId,
                    });
                    setShowEmailCode(true);
                } else {
                    setError('Two-factor authentication is required but no supported method was found.');
                }
            } else {
                setError('Sign in could not be completed. Please try again.');
            }
        } catch (err: unknown) {
            setError(getErrorMessage(err, 'Invalid email or password. Please try again.'));
        } finally {
            setLoading(false);
        }
    };

    const handleCodeSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);
        if (!isLoaded || !signIn) return;
        setLoading(true);

        try {
            const result = await signIn.attemptSecondFactor({
                strategy: 'email_code' as any,
                code,
            });

            if (result.status === 'complete') {
                await setActive({ session: result.createdSessionId });
                router.push('/');
            } else {
                setError('Verification failed. Please try again.');
            }
        } catch (err: unknown) {
            setError(getErrorMessage(err, 'Invalid verification code. Please check and try again.'));
        } finally {
            setLoading(false);
        }
    };

    const handleOAuth = (strategy: 'oauth_google' | 'oauth_apple') => {
        if (!isLoaded || !signIn) return;
        signIn.authenticateWithRedirect({
            strategy,
            redirectUrl: '/sign-in/sso-callback',
            redirectUrlComplete: '/',
        });
    };

    // ── 2FA Verification Screen ──
    if (showEmailCode) {
        return (
            <div className="w-full space-y-6 rounded-2xl border border-stone-200 bg-white p-8 shadow-sm">
                <header className="space-y-2">
                    <h1 className="text-2xl font-semibold text-stone-900">Verify your identity</h1>
                    <p className="text-sm text-stone-500">A verification code has been sent to your email.</p>
                </header>
                <form onSubmit={handleCodeSubmit} className="space-y-4">
                    {error && (
                        <div className="rounded-lg bg-red-50 border border-red-100 px-3 py-2">
                            <p className="text-sm text-red-600">{error}</p>
                        </div>
                    )}
                    <div>
                        <label htmlFor="code" className="mb-1 block text-sm font-medium text-stone-700">
                            Verification code
                        </label>
                        <input
                            id="code"
                            type="text"
                            inputMode="numeric"
                            autoComplete="one-time-code"
                            value={code}
                            onChange={(e) => setCode(e.target.value)}
                            className="w-full rounded-lg border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm outline-none focus:border-stone-400 focus:ring-1 focus:ring-stone-400 tracking-widest text-center text-lg font-mono"
                            placeholder="000000"
                            maxLength={6}
                            required
                        />
                    </div>
                    <button
                        type="submit"
                        disabled={loading || code.length < 6}
                        className="w-full rounded-lg bg-stone-900 px-3 py-2.5 text-sm font-medium text-white hover:bg-stone-800 disabled:opacity-50 transition-colors"
                    >
                        {loading ? 'Verifying…' : 'Verify'}
                    </button>
                </form>
                <button
                    type="button"
                    onClick={() => { setShowEmailCode(false); setCode(''); setError(null); }}
                    className="w-full text-center text-xs text-stone-400 hover:text-stone-600 transition-colors"
                >
                    ← Back to sign in
                </button>
            </div>
        );
    }

    // ── Main Sign In Form ──
    return (
        <div className="w-full space-y-6 rounded-2xl border border-stone-200 bg-white p-8 shadow-sm">
            <header className="space-y-2">
                <h1 className="text-2xl font-semibold text-stone-900">Welcome back</h1>
                <p className="text-sm text-stone-500">Sign in to your AI support dashboard.</p>
            </header>

            {/* OAuth Buttons First */}
            <div className="flex flex-col gap-2">
                <button
                    type="button"
                    onClick={() => handleOAuth('oauth_google')}
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50 transition-colors"
                >
                    <svg className="h-4 w-4" viewBox="0 0 24 24">
                        <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                        <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                        <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                        <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                    </svg>
                    Continue with Google
                </button>
                <button
                    type="button"
                    onClick={() => handleOAuth('oauth_apple')}
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50 transition-colors"
                >
                    <svg className="h-4 w-4" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09l.01-.01zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z" />
                    </svg>
                    Continue with Apple
                </button>
            </div>

            <div className="relative">
                <div className="absolute inset-0 flex items-center"><div className="w-full border-t border-stone-200" /></div>
                <div className="relative flex justify-center text-xs"><span className="bg-white px-2 text-stone-400">or</span></div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
                {error && (
                    <div className="rounded-lg bg-red-50 border border-red-100 px-3 py-2">
                        <p className="text-sm text-red-600">{error}</p>
                    </div>
                )}
                <div>
                    <label htmlFor="email" className="mb-1 block text-sm font-medium text-stone-700">Email address</label>
                    <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com" autoComplete="email"
                        className="w-full rounded-lg border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm outline-none focus:border-stone-400 focus:ring-1 focus:ring-stone-400" required />
                </div>
                <div>
                    <label htmlFor="password" className="mb-1 block text-sm font-medium text-stone-700">Password</label>
                    <input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                        placeholder="Enter your password" autoComplete="current-password"
                        className="w-full rounded-lg border border-stone-200 bg-stone-50 px-3 py-2.5 text-sm outline-none focus:border-stone-400 focus:ring-1 focus:ring-stone-400" required />
                </div>

                <div id="clerk-captcha"></div>

                <button
                    type="submit"
                    disabled={loading}
                    className="w-full rounded-lg bg-stone-900 px-3 py-2.5 text-sm font-medium text-white hover:bg-stone-800 disabled:opacity-50 transition-colors"
                >
                    {loading ? 'Signing in…' : 'Sign In'}
                </button>
            </form>

            <p className="text-center text-xs text-stone-500">
                Don&apos;t have an account?{' '}
                <Link href="/sign-up" className="font-semibold text-stone-900 hover:text-stone-700">
                    Sign up
                </Link>
            </p>
        </div>
    );
}
