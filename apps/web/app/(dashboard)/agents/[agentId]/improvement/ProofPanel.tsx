'use client';

import { Panel } from '@repo/ui/card';
import { Stat, StatGrid } from '@repo/ui/stat';

import {
    PROOF_EMPTY, outdatedNote, proofFigures, proofNote, repeatLine, showProof,
} from '../../../../features/improvement/proof';
import type { LearnedProof, LearningSettings } from '../../../../lib/api';

// .dark rather than dark:, which follows the OS instead of the app theme.
const FIGURE = 'p-5 [.dark_&]:border-subtle';

export function ProofPanel({ proof, learning }: { proof?: LearnedProof; learning?: LearningSettings }) {
    if (!proof || !showProof(proof, learning)) return null;
    const figures = proofFigures(proof);

    return (
        <Panel title="What teaching has done" hint={proofNote(proof)}>
            {proof.learned === 0 ? (
                <p className="text-[13px] text-muted">{PROOF_EMPTY}</p>
            ) : (
                <StatGrid columns={3}>
                    <Stat className={FIGURE} {...figures.learned} />
                    <Stat className={FIGURE} {...figures.answered} />
                    <Stat className={FIGURE} {...figures.repeats}>
                        {proof.repeats.length > 0 && (
                            <ul className="mt-3 space-y-1 border-t border-ghost pt-3" aria-label="Answers still handed off">
                                {proof.repeats.map((repeat) => (
                                    <li key={repeat.id} className="truncate text-[12px] text-foreground" title={repeat.question}>
                                        {repeatLine(repeat)}
                                    </li>
                                ))}
                            </ul>
                        )}
                    </Stat>
                </StatGrid>
            )}
            {outdatedNote(proof) && <p className="mt-4 text-[13px] text-foreground">{outdatedNote(proof)}</p>}
            {proof.truncated && <p className="mt-3 text-[12px] text-muted">Hand-offs are counted from the most recent ones only.</p>}
        </Panel>
    );
}
