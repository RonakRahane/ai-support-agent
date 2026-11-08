import type { Metadata, Viewport } from "next";
import { INTRO_KEY } from "@/components/introKey";
import { SentryClientInit } from "@/components/SentryClientInit";
import "./globals.css";
import { BRAND } from "../lib/brand";
import { DEMO_WIDGET } from "../lib/demoWidget";
import { DESCRIPTION, SITE_URL } from "../lib/site";

const inline = (value: string) => JSON.stringify(value).replace(/</g, "\\u003c");

const widgetLoader = DEMO_WIDGET && `
(function () {
  var key = "qwesto-widget-visited";
  var agentId = ${inline(DEMO_WIDGET.key)};
  var src = ${inline(DEMO_WIDGET.src)};
  var apiBase = ${inline(DEMO_WIDGET.apiBase)};
  var firstVisit = false;

  try {
    firstVisit = !sessionStorage.getItem(key);

    if (firstVisit) {
      sessionStorage.setItem(key, "1");
    }
  } catch (e) {
    firstVisit = true;
  }

  function loadWidget() {
    if (
      document.querySelector(
        'script[data-agent-id="' + agentId + '"]'
      )
    ) {
      return;
    }

    var script = document.createElement("script");
    script.src = src;
    script.async = true;

    script.setAttribute("data-agent-id", agentId);
    script.setAttribute("data-api-base", apiBase);

    document.body.appendChild(script);
  }

  function loadWhenBodyReady() {
    if (document.body) {
      loadWidget();
    } else {
      document.addEventListener("DOMContentLoaded", loadWidget, {
        once: true
      });
    }
  }

  if (
    !firstVisit ||
    document.documentElement.dataset.intro === "seen"
  ) {
    loadWhenBodyReady();
    return;
  }

  var preload = document.createElement("link");
  preload.rel = "preload";
  preload.as = "script";
  preload.href = src;
  document.head.appendChild(preload);

  function onIntroStart() {
    window.setTimeout(loadWhenBodyReady, 2000);
  }

  if (
    document.documentElement.classList.contains("intro-go")
  ) {
    onIntroStart();
  } else {
    window.addEventListener("qwesto:intro-start", onIntroStart, {
      once: true
    });
  }
})();
`;


const TITLE = `${BRAND} — AI customer support that never guesses, for websites and Shopify stores`;

export const metadata: Metadata = {
  ...(SITE_URL
    ? { metadataBase: new URL(SITE_URL), alternates: { canonical: "/" } }
    : {}),
  title: TITLE,
  description: DESCRIPTION,
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    type: "website",
    siteName: BRAND,
  },
  twitter: {
    card: "summary",
    title: TITLE,
    description: DESCRIPTION,
  },
};

export const viewport: Viewport = {
  themeColor: "#e9eae5",
  width: "device-width",
  initialScale: 1,
};

const introSeen = `try{if(sessionStorage.getItem(${JSON.stringify(
  INTRO_KEY
)})&&!/[?&]intro\\b/.test(location.search))document.documentElement.dataset.intro="seen"}catch(e){}`;

const introGo = `(function(){var d=document,r=d.documentElement,on=false,capped=false;if(r.dataset.intro==="seen")return;function go(){if(on||d.visibilityState!=="visible"||!(capped||d.readyState==="complete"))return;on=true;(d.fonts&&d.fonts.ready||Promise.resolve()).then(function(){requestAnimationFrame(function(){requestAnimationFrame(function(){r.classList.add("intro-go");
window.dispatchEvent(new Event("qwesto:intro-start"));})})})}addEventListener("load",go);d.addEventListener("visibilitychange",go);setTimeout(function(){capped=true;go()},2300)})()`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <script dangerouslySetInnerHTML={{ __html: introSeen }} />
        <script dangerouslySetInnerHTML={{ __html: introGo }} />
        {widgetLoader && <script dangerouslySetInnerHTML={{ __html: widgetLoader }} />}
      </head>
      <body>
        <SentryClientInit />
        {children}
      </body>
    </html>
  );
}
