'use client';

import { AuthenticateWithRedirectCallback } from '@clerk/nextjs';

export default function SSOCallbackPage() {
    return (
        <div className="flex min-h-[200px] items-center justify-center">
            <AuthenticateWithRedirectCallback
                continueSignUpUrl="/sign-up/continue"
                afterSignUpUrl="/"
                afterSignInUrl="/"
            />
        </div>
    );
}
