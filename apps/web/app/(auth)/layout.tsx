"use client";

import Link from 'next/link';
import { HOME_URL } from '../lib/brand';
import { Wordmark } from '../components/Wordmark';

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative min-h-screen w-full bg-base">
      <header className="absolute inset-x-0 top-0 flex justify-center pt-6 sm:pt-12 [zoom:0.82] sm:[zoom:0.7]">
        <Link href={HOME_URL}>
          <Wordmark className="text-[20px] leading-none" />
        </Link>
      </header>
      <main className="min-h-screen flex items-center justify-center px-4 py-16 sm:px-8 sm:py-24">
        <div className="w-full max-w-[420px] [zoom:0.82] sm:[zoom:0.7]">
          {children}
        </div>
      </main>
    </div>
  );
}
