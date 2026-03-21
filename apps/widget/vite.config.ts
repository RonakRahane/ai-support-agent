import { defineConfig } from 'vite';

export default defineConfig({
  build: {
    lib: {
      entry: 'src/index.ts',
      name: 'SupportWidget',
      fileName: () => 'widget.js',
      formats: ['iife'],
    },
    outDir: '../web/public',
    minify: 'esbuild',
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
    // Target modern browsers for small bundle size
    target: 'es2020',
    // Inline all CSS
    cssCodeSplit: false,
  },
});
