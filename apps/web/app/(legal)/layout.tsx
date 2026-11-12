// These pages must stay readable without an account, because sign-up links to them.

import Link from 'next/link';
import { HOME_URL } from '../lib/brand';
import { Wordmark } from '../components/Wordmark';
import { PRIVACY_PATH, REFUND_PATH, TERMS_PATH } from '../lib/legal';

export default function LegalLayout({ children }: { children: React.ReactNode }) {
    return (
        <div className="legal-page-theme min-h-screen w-full bg-[#e9eae5] text-[#262626]">
            <header className="mx-auto flex w-full max-w-[760px] items-center justify-between px-5 pt-8 sm:px-8">
                <Link href={HOME_URL} aria-label="Questo sign-in" className="text-[#262626] transition-colors hover:text-black">
                    <Wordmark className="text-[17px] font-semibold leading-none text-[#262626]" />
                </Link>
                <nav className="flex items-center gap-5 font-mono text-[12px] tracking-wider uppercase text-[#262626]/60">
                    <Link href={TERMS_PATH} className="transition-colors hover:text-[#262626]">Terms</Link>
                    <Link href={PRIVACY_PATH} className="transition-colors hover:text-[#262626]">Privacy</Link>
                    <Link href={REFUND_PATH} className="transition-colors hover:text-[#262626]">Refund Policy</Link>
                </nav>
            </header>
            <main className="mx-auto w-full max-w-[760px] px-5 pb-24 pt-14 sm:px-8">{children}</main>
        </div>
    );
}
