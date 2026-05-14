import { config } from "@repo/eslint-config/react-internal";

/**
 * The design system's own no-raw-colour rule.
 *
 * The same restriction the web app carries (apps/web/eslint.config.js), applied
 * here for the obvious reason: a token layer whose primitives are allowed to
 * hard-code `#8a8a93` is not a token layer. There are no exemptions in this
 * package — nothing in `packages/ui` renders outside the dashboard stylesheet.
 *
 * Duplicated rather than shared through @repo/eslint-config because the two
 * copies differ in the part that matters — the exemption list — and a shared
 * rule with an app-specific allowlist parameter is harder to read than twelve
 * lines said twice.
 */
const RAW_HEX = String.raw`#[0-9a-fA-F]{3,8}`;
const RAW_PALETTE = String.raw`-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9]{2,3}`;

const HEX_MESSAGE =
  "Raw hex colour. Use a token: bg-surface, text-muted, border-ghost, text-success/warning/danger/info. Tokens are defined for both themes; a hex value is not.";
const PALETTE_MESSAGE =
  "Raw Tailwind palette colour. Use a semantic tone (Tone in src/tone.ts) so the colour follows the theme.";

export default [
  ...config,
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        { selector: `Literal[value=/${RAW_HEX}/]`, message: HEX_MESSAGE },
        { selector: `TemplateElement[value.raw=/${RAW_HEX}/]`, message: HEX_MESSAGE },
        { selector: `Literal[value=/${RAW_PALETTE}/]`, message: PALETTE_MESSAGE },
        { selector: `TemplateElement[value.raw=/${RAW_PALETTE}/]`, message: PALETTE_MESSAGE },
      ],
    },
  },
];
