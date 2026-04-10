'use client';

import { TrendingUp, TrendingDown, BarChart3, ShieldCheck, Zap, DollarSign, AlertTriangle, CheckCircle } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

const kpis = [
    { label: 'Answer Rate', value: '87.4%', change: '+3.2%', up: true, icon: CheckCircle, color: 'emerald' },
    { label: 'Escalation Rate', value: '8.1%', change: '-1.4%', up: false, icon: AlertTriangle, color: 'amber' },
    { label: 'Avg. Confidence', value: '0.84', change: '+0.06', up: true, icon: ShieldCheck, color: 'blue' },
    { label: 'Cost / Ticket', value: '$0.03', change: '-12%', up: false, icon: DollarSign, color: 'purple' },
    { label: 'Avg. Response Time', value: '1.3s', change: '-0.2s', up: false, icon: Zap, color: 'teal' },
    { label: 'Total Conversations', value: '2,847', change: '+18%', up: true, icon: BarChart3, color: 'stone' },
];

const confidenceDistribution = [
    { range: 'HIGH (≥0.8)', count: 1842, pct: 64.7, color: 'bg-emerald-500' },
    { range: 'MEDIUM (0.5–0.8)', count: 651, pct: 22.9, color: 'bg-amber-500' },
    { range: 'LOW (<0.5)', count: 354, pct: 12.4, color: 'bg-red-500' },
];

const outcomeBreakdown = [
    { label: 'Answered directly', count: 2489, pct: 87.4, icon: '✅' },
    { label: 'Asked clarification', count: 127, pct: 4.5, icon: '❓' },
    { label: 'Escalated to human', count: 178, pct: 6.2, icon: '🔺' },
    { label: 'Policy blocked', count: 53, pct: 1.9, icon: '🚫' },
];

const weeklyTrend = [
    { day: 'Mon', answered: 412, escalated: 28 },
    { day: 'Tue', answered: 458, escalated: 31 },
    { day: 'Wed', answered: 501, escalated: 22 },
    { day: 'Thu', answered: 390, escalated: 35 },
    { day: 'Fri', answered: 445, escalated: 24 },
    { day: 'Sat', answered: 180, escalated: 14 },
    { day: 'Sun', answered: 103, escalated: 8 },
];

const maxWeekly = Math.max(...weeklyTrend.map((d) => d.answered + d.escalated));

const topEscalationReasons = [
    { reason: 'Low confidence — no matching docs', count: 62 },
    { reason: 'Refund amount exceeds policy limit', count: 41 },
    { reason: 'Account security / identity verification', count: 34 },
    { reason: 'Complex billing dispute', count: 24 },
    { reason: 'Legal topic detected', count: 17 },
];

const colorMap: Record<string, string> = {
    emerald: 'text-emerald-600 bg-emerald-50',
    amber: 'text-amber-600 bg-amber-50',
    blue: 'text-blue-600 bg-blue-50',
    purple: 'text-purple-600 bg-purple-50',
    teal: 'text-teal-600 bg-teal-50',
    stone: 'text-muted bg-base',
};

export default function DashboardPage() {
    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-6">
                
                {/* Midday Greeting */}
                <div className="mb-8 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Evening Anonymous,
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">here's a quick look at how things are going.</p>
                </div>

                {/* KPI Row */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                    {kpis.map((kpi) => {
                        const Icon = kpi.icon;
                        return (
                            <div key={kpi.label} className="bg-surface border border-ghost rounded-xl p-5 flex flex-col justify-between h-40 relative group">
                                <div className="flex items-center gap-2 text-muted mb-6">
                                    <Icon size={14} strokeWidth={1.5} />
                                    <span className="text-xs font-medium">{kpi.label}</span>
                                </div>
                                <div className="mt-auto space-y-4">
                                    <p className="text-[28px] font-medium tracking-tight text-foreground leading-none">{kpi.value}</p>
                                    <div className="flex items-center justify-between w-full text-[11px] text-muted border-t border-dashed border-ghost pt-3">
                                        <span>View detailed analysis</span>
                                        <span className={`font-mono text-[10px] tracking-wide ${kpi.up ? 'text-foreground' : 'text-foreground'}`}>
                                            {kpi.change}
                                        </span>
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>

                {/* Middle row: Confidence + Outcomes */}
                <div className="grid grid-cols-2 gap-6">

                    {/* Monthly Forecast (Replacing Confidence) */}
                    <div className="bg-surface border border-ghost rounded-xl p-6 h-[260px] flex flex-col">
                        <div className="flex items-center gap-2 text-muted mb-4">
                            <TrendingUp size={13} strokeWidth={1.5} />
                            <h3 className="text-xs font-medium tracking-tight">Forecast</h3>
                        </div>
                        <div className="space-y-4 flex-1">
                            <p className="text-[13px] text-muted font-medium">Automation projection</p>
                            <div className="h-[2px] w-full bg-ghost mt-6 rounded-full relative">
                                <div className="absolute top-0 left-0 h-full w-[80%] bg-foreground rounded-full" />
                            </div>
                            <div className="flex items-baseline gap-1 mt-6">
                                <span className="text-sm text-muted">Next month projection</span>
                                <span className="text-sm font-medium text-foreground ml-1">89%</span>
                            </div>
                        </div>
                        <div className="text-[11px] text-muted border-t border-dashed border-ghost pt-3 mt-auto">
                            View forecast details
                        </div>
                    </div>

                    {/* Outcome Breakdown */}
                    <div className="bg-surface border border-ghost rounded-xl p-6 h-[260px] flex flex-col">
                        <div className="flex items-center gap-2 text-muted mb-4">
                            <BarChart3 size={13} strokeWidth={1.5} />
                            <h3 className="text-xs font-medium tracking-tight">Resolution Outcomes</h3>
                        </div>
                        <div className="space-y-3.5 flex-1">
                            {outcomeBreakdown.slice(0, 3).map((item) => (
                                <div key={item.label} className="flex justify-between items-center text-[13px]">
                                    <div className="flex items-center gap-2">
                                        <span className="w-1.5 h-1.5 rounded-full bg-muted" />
                                        <span className="text-muted">{item.label}</span>
                                    </div>
                                    <span className="font-medium text-foreground">{item.pct}%</span>
                                </div>
                            ))}
                        </div>
                        <div className="text-[11px] text-muted border-t border-dashed border-ghost pt-3 mt-auto">
                            View outcome trends
                        </div>
                    </div>
                </div>

                {/* Bottom row: Weekly Trend + Top Escalation Reasons */}
                <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">

                    {/* Weekly Trend */}
                    <div className="col-span-1 lg:col-span-3 bg-surface border border-ghost rounded-xl p-6">
                        <div className="flex items-center gap-2 text-muted mb-4">
                            <BarChart3 size={13} strokeWidth={1.5} />
                            <h3 className="text-xs font-medium tracking-tight">Weekly Volume</h3>
                        </div>
                        <div className="flex items-end gap-3 h-44 mt-6">
                            {weeklyTrend.map((d) => {
                                const total = d.answered + d.escalated;
                                const answeredPct = (d.answered / total) * 100;
                                return (
                                    <div key={d.day} className="h-full flex-1 flex flex-col items-center justify-end gap-1.5">
                                        <span className="text-[10px] font-mono text-muted">{total}</span>
                                        <div className="w-full flex flex-col gap-px" style={{ height: `${(total / maxWeekly) * 100}%`, minHeight: 4 }}>
                                            <div className="w-full bg-foreground rounded-t-sm flex-1" style={{ flex: answeredPct }} />
                                            <div className="w-full bg-ghost rounded-b-sm" style={{ flex: 100 - answeredPct }} />
                                        </div>
                                        <span className="text-[10px] font-medium text-muted mt-1">{d.day}</span>
                                    </div>
                                );
                            })}
                        </div>
                    </div>

                    {/* Top Escalation Reasons */}
                    <div className="col-span-1 lg:col-span-2 bg-surface border border-ghost rounded-xl p-6">
                        <div className="flex items-center gap-2 text-muted mb-4">
                            <AlertTriangle size={13} strokeWidth={1.5} />
                            <h3 className="text-xs font-medium tracking-tight">Top Escalation Reasons</h3>
                        </div>
                        <div className="space-y-4 mt-6">
                            {topEscalationReasons.slice(0, 4).map((item, i) => (
                                <div key={item.reason} className="flex justify-between items-center text-[13px] border-b border-ghost shadow-none pb-2 last:border-0 last:pb-0">
                                    <span className="text-muted truncate pr-4">{item.reason}</span>
                                    <span className="font-medium text-foreground">{item.count}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
