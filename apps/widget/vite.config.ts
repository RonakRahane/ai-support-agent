import { gzipSync } from 'node:zlib';
import { readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig, type Plugin } from 'vite';

const OUT_DIR = resolve(__dirname, '../web/public');
const OUT_FILE = 'widget.js';

const GZIP_BUDGET_BYTES = 30 * 1024;

function sizeBudget(): Plugin {
  return {
    name: 'widget-size-budget',
    closeBundle() {
      const path = resolve(OUT_DIR, OUT_FILE);
      const raw = statSync(path).size;
      const gzip = gzipSync(readFileSync(path)).length;
      const pct = Math.round((gzip / GZIP_BUDGET_BYTES) * 100);

      this.info(
        `${OUT_FILE}: ${(raw / 1024).toFixed(1)} kB raw, ${(gzip / 1024).toFixed(2)} kB gzip ` +
        `(${pct}% of the ${GZIP_BUDGET_BYTES / 1024} kB budget)`,
      );

      if (gzip > GZIP_BUDGET_BYTES) {
        this.error(
          `${OUT_FILE} is ${(gzip / 1024).toFixed(2)} kB gzipped, over the ` +
          `${GZIP_BUDGET_BYTES / 1024} kB budget.`,
        );
      }
    },
  };
}

// esbuild cannot minify CSS inside template strings, so comments and indentation are stripped here.
function compactStyleSheets(): Plugin {
  return {
    name: 'widget-compact-stylesheets',
    transform(code, id) {
      // Markup and controller files only lose indentation: they hold visible text or logic the CSS passes could damage.
      if (/widget-core\/src\/(chat\/markup|launcher|mount|dock)\.ts$/.test(id)) {
        return { code: code.replace(/\n[ \t]+/g, '\n'), map: null };
      }
      if (!/widget-core\/src\/styles\/(panel|launcher|searchbar|conversation|goo|activity)\.ts$/.test(id)) return null;
      return {
        code: code
          .replace(/\/\/[^\n]*/g, '')
          .replace(/\/\*[\s\S]*?\*\//g, '')
          .replace(/\n[ \t]*/g, ' ')
          .replace(/([:;,{])[ \t]+/g, '$1')
          .replace(/[ \t]+([{}])/g, '$1'),
        map: null,
      };
    },
  };
}

export default defineConfig({
  plugins: [compactStyleSheets(), sizeBudget()],
  build: {
    lib: {
      entry: 'src/index.ts',
      name: 'SupportWidget',
      fileName: () => OUT_FILE,
      formats: ['iife'],
    },
    outDir: OUT_DIR,
    // public/ holds files this build does not own.
    emptyOutDir: false,
    minify: 'esbuild',
    sourcemap: true,
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
    target: 'es2020',
    cssCodeSplit: false,
  },
});
