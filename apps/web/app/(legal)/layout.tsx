// These pages must stay readable without an account, because sign-up links to them.

import Link from 'next/link';
import { Wordmark } from '../components/Wordmark';
import { PRIVACY_PATH, TERMS_PATH } from '../lib/legal';

export default function LegalLayout({ children }: { children: React.ReactNode }) {
    return (
        <div className="min-h-screen w-full bg-base">
            <header className="mx-auto flex w-full max-w-[760px] items-center justify-between px-5 pt-8 sm:px-8">
                <Link href="/sign-in" aria-label="Questo sign-in">
                    <Wordmark className="text-[16px] leading-none text-foreground/75" />
                </Link>
                <nav className="flex items-center gap-5 text-[13px] text-muted">
                    <Link href={TERMS_PATH} className="transition-colors hover:text-foreground">Terms</Link>
                    <Link href={PRIVACY_PATH} className="transition-colors hover:text-foreground">Privacy</Link>
                </nav>
            </header>
            <main className="mx-auto w-full max-w-[760px] px-5 pb-24 pt-14 sm:px-8">{children}</main>
        </div>
    );
}
