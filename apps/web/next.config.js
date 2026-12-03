// Turbopack and file tracing share one root so workspace packages resolve.

import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Account-level moves only; never list /admin, since redirects run before routing and would hide it.
const MOVED = [
  { source: '/dashboard', destination: '/', permanent: true },
  { source: '/plans', destination: '/billing', permanent: true },
  { source: '/billing/plans', destination: '/billing', permanent: true },
];

// X-Frame-Options stops other sites framing the dashboard to trick a click.
// No CSP on purpose: it would need Clerk and API origins that vary per deployment.
const SECURITY_HEADERS = [
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
  {
    key: 'Strict-Transport-Security',
    value: 'max-age=31536000; includeSubDomains',
  },
];

const MONOREPO_ROOT = path.resolve(__dirname, '../../');

const nextConfig = {
  experimental: {
    agentUpgrade: 'security',
  },
  outputFileTracingRoot: MONOREPO_ROOT,
  turbopack: {
    root: MONOREPO_ROOT,
  },
  env: {
    NEXT_PUBLIC_SENTRY_DSN:
      process.env.NEXT_PUBLIC_SENTRY_DSN || process.env.SENTRY_DSN || '',
  },
  async redirects() {
    return MOVED;
  },
  async headers() {
    return [{ source: '/:path*', headers: SECURITY_HEADERS }];
  },
};

export default nextConfig;
