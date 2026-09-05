'use client';

// Handled means no hand-off and no thumbs-down, which does not prove the answer was right.

import { Panel } from '@repo/ui/card';

import { RateTrend } from '../../../../components/charts/RateTrend';
import {
    handledFigures, percent, trendPoints, weekCard, type RateFigure,
} from '../../../../features/improvement/measure';
import type { HandledByAi } from '../../../../lib/api';
import { outcomeColor } from '../../../../lib/chartColors';

const LABEL = 'text-[11px] font-medium uppercase tracking-[0.08em] text-muted';

export function HandledPanel({ handled }: { handled: HandledByAi }) {
    const { month, week } = handledFigures(handled);
    const points = trendPoints(handled);
    const plotted = points.some((p) => p.rate !== null);

    return (
        <Panel title="Handled by AI" hint="Answered without a hand-off to a person or a thumbs-down.">
            <div className="grid grid-cols-1 gap-5 sm:gap-8 lg:grid-cols-[minmax(0,13rem)_minmax(0,1fr)]">
                <div className="grid grid-cols-2 gap-4 sm:gap-6 lg:grid-cols-1 lg:content-start lg:gap-0">
                    <Headline figure={month} />
                    <div className="border-l border-ghost pl-6 lg:mt-6 lg:border-l-0 lg:border-t lg:pl-0 lg:pt-5">
                        <p className={LABEL}>Last 7 days</p>
                        <p className="mt-2.5 text-[20px] font-semibold leading-none tracking-[-0.01em] text-foreground">
                            {week.value}
                        </p>
                        <p className="mt-2 text-[12px] leading-relaxed text-muted">{week.note}</p>
                    </div>
                </div>

                <div className="min-w-0">
                    <p className={`${LABEL} mb-3`}>Last {points.length || 12} weeks</p>
                    <div className="relative">
                        <RateTrend
                            title="Handled by AI, each week"
                            points={points}
                            color={outcomeColor('answered')}
                            format={percent}
                            describe={weekCard}
                        />
                        {!plotted && (
                            <p className="pointer-events-none absolute inset-0 flex items-center justify-center pb-6 text-[13px] text-muted">
                                <span className="bg-card px-3">No conversations to chart</span>
                            </p>
                        )}
                    </div>
                </div>
            </div>
        </Panel>
    );
}

function Headline({ figure }: { figure: RateFigure }) {
    return (
        <div>
            <p className="text-[24px] sm:text-[32px] font-semibold leading-none tracking-[-0.02em] text-foreground">{figure.value}</p>
            <p className="mt-3 text-[12px] leading-relaxed text-muted">{figure.note}</p>
        </div>
    );
}
