// The widget's only innerHTML write, made through a Trusted Types policy named support-widget.
// The policy does not sanitise: markup builders escape every value with esc first.

type Policy = { createHTML(markup: string): unknown };
type TrustedTypesWindow = {
  trustedTypes?: { createPolicy(name: string, rules: { createHTML(markup: string): string }): Policy };
};

const policies = new WeakMap<object, Policy | null>();

export function setHTML(el: Element, markup: string): void {
  const win = (el.ownerDocument.defaultView ?? globalThis) as unknown as TrustedTypesWindow;
  let policy = policies.get(win);
  if (policy === undefined) {
    try {
      policy = win.trustedTypes?.createPolicy('support-widget', { createHTML: (s) => s }) ?? null;
    } catch {
      policy = null;
    }
    policies.set(win, policy);
  }
  el.innerHTML = (policy ? policy.createHTML(markup) : markup) as string;
}
