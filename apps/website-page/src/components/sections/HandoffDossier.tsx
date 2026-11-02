import { Status } from "../ui/Primitives";

export function Dossier() {
  return (
    <div>
      <div className="lift-3 overflow-hidden rounded-[8px] bg-surface">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-5 pt-4">
          <span className="eyebrow text-ink-55">Ticket</span>
          <span className="m2 text-ink-55">ESC-2F19A4</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 px-5 pb-4 pt-1">
          <Status tone="neutral" dot={false}>
            High
          </Status>
          <Status tone="hold">Unclaimed</Status>
        </div>
      </div>

      <div className="flex flex-col">
        <Field label="Why it was handed over">
          <p className="m1 text-cite">Sources disagree</p>
          <p className="mt-2 copy text-ink">
            Customer wants to return a holiday-sale gift after 41 days. The
            returns policy says 30 days and the holiday returns page says 60, so
            a person needs to decide which applies.
          </p>
        </Field>

        <Field label="The customer asked">
          <p className="copy text-ink-70">
            &ldquo;Can I still return a gift from the holiday sale? It&rsquo;s
            been 41 days.&rdquo;
          </p>
        </Field>

        <Field label="Documents searched">
          <div className="flex flex-wrap gap-2">
            {["Returns policy", "Holiday returns"].map((d) => (
              <span
                key={d}
                className="inline-flex items-center gap-1.5 rounded-[6px] bg-cite-tint px-2 py-[3px] text-[12px] text-cite"
              >
                <svg
                  aria-hidden
                  viewBox="0 0 10 12"
                  className="h-[11px] w-[11px] shrink-0"
                >
                  <path
                    d="M1 1.6A.6.6 0 0 1 1.6 1h4.2L9 4.2v6.2a.6.6 0 0 1-.6.6H1.6a.6.6 0 0 1-.6-.6z"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1"
                  />
                  <path
                    d="M5.8 1v3.2H9"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1"
                  />
                </svg>
                {d}
              </span>
            ))}
          </div>
        </Field>

        <Field label="Customer mood">
          <div className="flex flex-wrap items-center gap-2">
            <Status tone="hold" dot={false}>
              Getting more upset
            </Status>
            <span className="small text-ink-70">
              so the ticket moved up the list
            </span>
          </div>
        </Field>

        <Field label="First response">
          <p className="m1 text-ink-70">Due in 12 min</p>
        </Field>

        <Field label="Customer was told" last>
          <div className="border-l-2 border-ember pl-4">
            <p className="copy text-ink">
              &ldquo;Our information on this isn&rsquo;t consistent, and
              I&rsquo;d rather not guess, so I&rsquo;ve passed this to our
              support team — someone will reply right here in this chat. Your
              reference is ESC-2F19A4.&rdquo;
            </p>
            <p className="mt-3 m2 text-ink-55">
              checked before sending · your reply appears in the same chat
            </p>
          </div>
        </Field>
      </div>

      <div className="flex flex-col items-start gap-1 border-t border-[color:var(--color-line)] px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:gap-3 sm:px-6">
        <span className="m2 text-ink-55">Nobody has claimed this</span>
        <span className="m2 text-ink-55">opened 2 min ago</span>
      </div>
    </div>
  );
}

function Field({
  label,
  children,
  last,
}: {
  label: string;
  children: React.ReactNode;
  last?: boolean;
}) {
  return (
    <div
      className={`grid grid-cols-1 gap-2.5 px-6 py-5 sm:grid-cols-12 sm:gap-6 ${
        last ? "" : "border-b border-[color:var(--color-line-soft)]"
      }`}
    >
      <span className="eyebrow text-ink-55 sm:col-span-3 sm:pt-[3px]">
        {label}
      </span>
      <div className="sm:col-span-9">{children}</div>
    </div>
  );
}
