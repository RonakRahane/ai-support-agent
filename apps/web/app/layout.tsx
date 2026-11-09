import type { Metadata, Viewport } from "next";
import { Archivo, Inter, JetBrains_Mono } from 'next/font/google';
import "./globals.css";
import '../instrumentation-client';
import { ClerkProvider } from '@clerk/nextjs';
import { ThemeProvider } from "./components/theme-provider";
import { BRAND } from './lib/brand';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

const archivo = Archivo({
  subsets: ['latin'],
  weight: '500',
  variable: '--font-archivo',
  display: 'swap',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-mono',
  display: 'swap',
});

export const metadata: Metadata = {
  title: BRAND,
  description: 'Support AI that refuses to guess: it answers only from your store\'s own knowledge.',
  icons: {
    icon: [
      { url: '/favicon.ico', sizes: 'any' },
      { url: '/icon.png', type: 'image/png' },
    ],
    apple: '/icon.png',
  },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <ClerkProvider
      signInUrl="/sign-in"
      signUpUrl="/sign-up"
      signInFallbackRedirectUrl="/"
      signUpFallbackRedirectUrl="/"
    >
      <html lang="en" suppressHydrationWarning className={`${inter.variable} ${archivo.variable} ${jetbrainsMono.variable}`}>
        <body className="bg-base text-foreground antialiased transition-colors duration-300 font-sans tracking-normal selection:bg-foreground selection:text-base">
          <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
            {children}
          </ThemeProvider>
        </body>
      </html>
    </ClerkProvider>
  );
}
