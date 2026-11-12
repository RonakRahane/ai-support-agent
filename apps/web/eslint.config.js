// public/widget.js is Vite build output from apps/widget; it is ignored here and linted at source.

import { nextJsConfig } from "@repo/eslint-config/next-js";

const RAW_HEX = String.raw`(?:#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![0-9a-zA-Z_-])|\[#[0-9a-fA-F]{3,8}\])`;
const RAW_PALETTE = String.raw`-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9]{2,3}`;

const HEX_MESSAGE =
  "Raw hex colour. Use a token from app/globals.css — bg-base, bg-surface, " +
  "text-foreground, text-muted, border-ghost, or the status tokens " +
  "text-success / text-warning / text-danger / text-info. Tokens are defined " +
  "for both themes; a hex value is only ever correct in one of them.";

const PALETTE_MESSAGE =
  "Raw Tailwind palette colour. Use a semantic status token instead — " +
  "text-success, bg-warning/10, border-danger/20 — or a @repo/ui primitive " +
  "with a `tone`. The fixed palette does not follow the theme, and its 500 " +
  "rung does not clear AA on the light background.";

// @repo/eslint-config loads eslint-plugin-only-warn, which patches
// Linter.verify and rewrites every error to a warning. Nothing can fail as an error, so the
// --max-warnings ceiling in package.json is the real gate and must equal the true warning count.
const restrict = (...entries) => ["error", ...entries];
const hexEntries = [
  { selector: `Literal[value=/${RAW_HEX}/]`, message: HEX_MESSAGE },
  { selector: `TemplateElement[value.raw=/${RAW_HEX}/]`, message: HEX_MESSAGE },
];
const paletteEntries = [
  { selector: `Literal[value=/${RAW_PALETTE}/]`, message: PALETTE_MESSAGE },
  { selector: `TemplateElement[value.raw=/${RAW_PALETTE}/]`, message: PALETTE_MESSAGE },
];

export default [
  {
    ignores: [
      "public/widget.js",
      "public/widget.js.map",
      ".next/**",
      "next-env.d.ts",
    ],
  },
  ...nextJsConfig,
  {
    files: ["**/*.ts", "**/*.tsx"],
    rules: {
      "max-lines": [
        "warn",
        { max: 300, skipBlankLines: false, skipComments: false },
      ],
      "max-lines-per-function": [
        "warn",
        { max: 80, skipBlankLines: false, skipComments: false },
      ],
      "no-console": ["warn", { allow: ["warn", "error"] }],
    },
  },

  {
    files: ["app/**/*.ts", "app/**/*.tsx"],
    rules: { "no-restricted-syntax": restrict(...hexEntries) },
  },

  {
    files: ["app/**/playground/previewDocument.ts"],
    rules: { "no-restricted-syntax": "off" },
  },

  {
    files: ["app/(auth)/sign-in/**", "app/(auth)/sign-up/**", "app/(legal)/**"],
    rules: { "no-restricted-syntax": "off" },
  },

  // The palette rule is enabled per file on pages already clean: turning it on everywhere would
  // blow the warning ceiling. The list only grows, and a listed page cannot regress.
  {
    files: [
      "app/(dashboard)/page.tsx",
      "app/(dashboard)/usage/page.tsx",
      "app/**/gaps/page.tsx",
      "app/(dashboard)/layout.tsx",
      "app/(dashboard)/settings/page.tsx",
      "app/(dashboard)/settings/ModelRegistry.tsx",
      "app/(dashboard)/billing/layout.tsx",
      "app/**/[[]agentId[]]/layout.tsx",
      "app/**/[[]agentId[]]/settings/page.tsx",
      "app/**/[[]agentId[]]/settings/AnswerControls.tsx",
      "app/components/layout/Sidebar.tsx",
      "app/components/layout/SidebarNav.tsx",
      "app/components/layout/TopBar.tsx",
      "app/components/layout/SectionTabs.tsx",
      "app/components/layout/LegacyAgentRedirect.tsx",
      "app/components/layout/agentRoute.ts",
      "app/components/layout/navConfig.ts",
      "app/**/activity/*.tsx",
      "app/features/inbox/*.ts",
      "app/**/integrations/deploy/*.ts",
      "app/**/integrations/deploy/*.tsx",
      "app/lib/api/widget.ts",
      "app/**/testing/*.tsx",
      "app/**/memory/*.tsx",
      "app/**/analytics/*.tsx",
      "app/**/gaps/*.tsx",
      "app/**/integrations/shopify/*.tsx",
      "app/(dashboard)/agents/*.tsx",
      "app/(dashboard)/billing/*.tsx",
      "app/**/sources/qa/*.tsx",
      "app/**/integrations/*.tsx",
      "app/(dashboard)/onboarding/*.tsx",
      "app/features/**/*.ts",
      "app/lib/api/*.ts",
    ],
    rules: { "no-restricted-syntax": restrict(...hexEntries, ...paletteEntries) },
  },
];
