'use client';

// An unknown projection is shown as unknown, never as zero days.

import { AlertTriangle } from '../../components/glyphs';
import { Card } from '@repo/ui/card';
import { Meter } from '@repo/ui/meter';
import { toneSurface } from '@repo/ui/tone';
import type { CreditBalance } from '../../lib/api';
import {
    balanceMeter, creditMonth, depletionNotice, projectionLabel, resetLabel, statementSentence,
} from '../../features/billing/credits';

export function CreditBalanceCard({ balance }: { balance: CreditBalance }) {
    const notice = depletionNotice(balance);
    const meter = balanceMeter(balance);
    const spendable = balance.consumed + balance.balance;
    const sum = statementSentence(balance);
    const reset = resetLabel(balance.period);

    return (
        <Card className="space-y-4">
            <div className="flex flex-wrap items-baseline justify-between gap-3">
                <h3 className="text-[16px] font-semibold tracking-[-0.01em] text-foreground">Credits</h3>
                <span className="text-[11px] text-muted">
                    {creditMonth(balance.period)}
                    {reset && !balance.unlimited ? ` · plan credits renew ${reset}` : ''}
                </span>
            </div>

            <div className="flex flex-wrap items-end justify-between gap-4">
                <p className="text-[24px] sm:text-[32px] font-medium leading-none tracking-tight text-foreground">
                    {balance.unlimited ? 'Unlimited' : balance.balance.toLocaleString()}
                    {!balance.unlimited && (
                        <span className="ml-2 text-[13px] font-normal text-muted">
                            of {spendable.toLocaleString()} left
                        </span>
                    )}
                </p>
                <p className="text-[12px] text-muted">{projectionLabel(balance)}</p>
            </div>

            {!balance.unlimited && (
                <Meter
                    percent={meter.percent}
                    tone={meter.tone}
                    height={6}
                    label="Credits remaining"
                    className="border border-ghost"
                />
            )}

            <p className="text-[11px] leading-relaxed text-muted">
                {balance.unlimited ? (
                    'This plan is not metered: answers, crawling and indexing use no credits.'
                ) : (
                    <>
                        Each answer uses its model&rsquo;s credits, shown beside the model in agent settings;
                        adding a website or file is charged per page and per 2,000 characters.{' '}
                        {sum ? `This month: ${sum}.` : `${balance.consumed.toLocaleString()} used this month.`}
                    </>
                )}
            </p>

            {notice && (
                <div
                    className={`flex items-start gap-2 rounded-xl border p-3 text-[13px] ${toneSurface[notice.tone]}`}
                >
                    <AlertTriangle size={15} className="mt-0.5 shrink-0" />
                    <span>
                        <span className="font-medium">{notice.headline}.</span> {notice.detail}
                    </span>
                </div>
            )}
        </Card>
    );
}
