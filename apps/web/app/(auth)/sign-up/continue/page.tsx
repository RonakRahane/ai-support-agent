'use client';

import * as React from 'react';
import { useSignUp } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import Link from 'next/link';

const MAX_USERNAME_RETRIES = 5;

export default function ContinueSignUpPage() {
    const { isLoaded, signUp, setActive } = useSignUp();
    const router = useRouter();
    const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
    const attemptedRef = React.useRef(false);

    React.useEffect(() => {
        if (!isLoaded || !signUp || attemptedRef.current) return;
        attemptedRef.current = true;

        const completeSSOSignUp = async () => {
            try {
                if (signUp.status === 'complete') {
                    // Already complete — just activate and redirect
                    await setActive({ session: signUp.createdSessionId });
                    router.push('/');
                    return;
                }

                if (signUp.status !== 'missing_requirements') {
                    setErrorMsg('Unexpected sign-up state. Please try again.');
                    return;
                }

                // Build a username from Google/Apple profile data
                const first = signUp.firstName || '';
                const last = signUp.lastName || '';
                const email = signUp.emailAddress || '';
                const emailPrefix = email.split('@')[0] || '';

                // Prefer "firstlast", fallback to email prefix, worst case "user"
                let baseName = '';
                if (first && last) {
                    baseName = (first + last).toLowerCase().replace(/[^a-z0-9]/g, '');
                }
                if (!baseName && emailPrefix) {
                    baseName = emailPrefix.toLowerCase().replace(/[^a-z0-9._-]/g, '');
                }
                if (!baseName) {
                    baseName = 'user';
                }

                // Try with incrementing suffixes if the username is taken
                let lastError: string | null = null;
                for (let attempt = 0; attempt < MAX_USERNAME_RETRIES; attempt++) {
                    const suffix = attempt === 0 ? '' : String(Math.floor(Math.random() * 9999));
                    const candidateUsername = `${baseName}${suffix}`;

                    try {
                        const result = await signUp.update({ username: candidateUsername });

                        if (result.status === 'complete') {
                            await setActive({ session: result.createdSessionId });
                            router.push('/');
                            return;
                        }

                        // If still missing_requirements after username, something else is needed
                        if (result.status === 'missing_requirements') {
                            setErrorMsg('Additional information is required. Please sign up manually.');
                            return;
                        }
                    } catch (err: any) {
                        const code = err?.errors?.[0]?.code;
                        if (code === 'form_username_exists') {
                            // Username taken — retry with different suffix
                            lastError = `Username "${candidateUsername}" is already taken.`;
                            continue;
                        }
                        // For any other error, stop retrying
                        throw err;
                    }
                }

                // All retries exhausted
                setErrorMsg(lastError || 'Could not generate a unique username. Please sign up manually.');
            } catch (err: any) {
                console.error('SSO continue error:', err);
                const code = err?.errors?.[0]?.code;
                const message = err?.errors?.[0]?.longMessage || err?.errors?.[0]?.message;

                if (code === 'identifier_already_tied_to_another_user') {
                    setErrorMsg('This account is already registered. Please sign in instead.');
                } else {
                    setErrorMsg(message || 'Something went wrong completing your sign-up. Please try again.');
                }
            }
        };

        completeSSOSignUp();
    }, [isLoaded, signUp, setActive, router]);

    if (errorMsg) {
        return (
            <div className="w-full space-y-5 rounded-2xl border border-stone-200 bg-white p-8 shadow-sm text-center">
                <div className="rounded-lg bg-red-50 border border-red-100 px-4 py-3">
                    <p className="text-sm text-red-600">{errorMsg}</p>
                </div>
                <div className="flex flex-col gap-2">
                    <Link
                        href="/sign-in"
                        className="rounded-lg bg-stone-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-stone-800 transition-colors"
                    >
                        Go to Sign In
                    </Link>
                    <Link
                        href="/sign-up"
                        className="rounded-lg border border-stone-200 px-4 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50 transition-colors"
                    >
                        Sign Up Manually
                    </Link>
                </div>
            </div>
        );
    }

    return (
        <div className="flex w-full min-h-[40vh] flex-col items-center justify-center space-y-4 rounded-2xl border border-stone-200 bg-white p-8 shadow-sm">
            <div className="h-8 w-8 animate-spin rounded-full border-4 border-stone-200 border-t-stone-900" />
            <p className="text-sm text-stone-500">Setting up your account…</p>
        </div>
    );
}
