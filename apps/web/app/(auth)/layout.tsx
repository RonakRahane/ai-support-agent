"use client";

// Wider screens render at 70% zoom; phones keep full size so inputs stay readable.

import { Wordmark } from '../components/Wordmark';

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative min-h-screen w-full bg-base">
      <header className="absolute inset-x-0 top-0 flex justify-center pt-8 sm:pt-12 sm:[zoom:0.7]">
        <Wordmark className="text-[20px] leading-none" />
      </header>
      <main className="min-h-screen flex items-center justify-center px-6 py-20 sm:px-8 sm:py-24">
        <div className="w-full max-w-[420px] sm:[zoom:0.7]">
          {children}
        </div>
      </main>
    </div>
  );
}
