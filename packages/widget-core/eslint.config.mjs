import { config } from "@repo/eslint-config/base";

// No raw-colour rule: the widget renders on a merchant's page inside a sandboxed iframe, where the
// dashboard's CSS variables are undeclared and paint transparent, so literal hex values are intended.
export default [
  ...config,
  {
    files: ["src/**/*.ts", "tests/**/*.ts"],
    rules: {
      "max-lines": ["error", { max: 300, skipBlankLines: false, skipComments: false }],
      "no-console": ["warn", { allow: ["warn", "error"] }],
    },
  },
];
