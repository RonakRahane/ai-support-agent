// No key means no widget, never another environment's agent.

import { APP_URL } from "../components/links";

const key = (process.env.NEXT_PUBLIC_DEMO_WIDGET_KEY || "").trim();
const apiBase = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export const DEMO_WIDGET: { key: string; src: string; apiBase: string } | null = key
  ? { key, src: `${APP_URL}/widget.js`, apiBase }
  : null;
