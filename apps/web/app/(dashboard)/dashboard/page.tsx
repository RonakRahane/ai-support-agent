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
    stone: 'text-stone-600 bg-stone-100',
};

export default function DashboardPage() {
    return (
        <>
            <TopBar title="Dashboard" subtitle="Agent performance at a glance — last 7 days." />
            <div className="p-7 space-y-6">

                {/* KPI Row */}
                <div className="grid grid-cols-3 gap-4">
                    {kpis.map((kpi) => {
                        const Icon = kpi.icon;
                        return (
                            <div key={kpi.label} className="bg-white border border-stone-200 rounded-xl p-5 flex items-start gap-4">
                                <div className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${colorMap[kpi.color]}`}>
                                    <Icon size={18} />
                                </div>
                                <div>
                                    <p className="text-[11px] text-stone-400 font-medium mb-0.5">{kpi.label}</p>
                                    <div className="flex items-baseline gap-2">
                                        <p className="text-xl font-bold text-stone-900">{kpi.value}</p>
                                        <span className={`text-[11px] font-semibold flex items-center gap-0.5 ${kpi.up ? 'text-emerald-600' : 'text-blue-600'}`}>
                                            {kpi.up ? <TrendingUp size={11} /> : <TrendingDown size={11} />}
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

                    {/* Confidence Distribution */}
                    <div className="bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-5">Confidence Distribution</h3>
                        <div className="space-y-3.5">
                            {confidenceDistribution.map((item) => (
                                <div key={item.range}>
                                    <div className="flex items-center justify-between mb-1.5">
                                        <span className="text-xs text-stone-600 font-medium">{item.range}</span>
                                        <span className="text-xs text-stone-400">{item.count.toLocaleString()} ({item.pct}%)</span>
                                    </div>
                                    <div className="h-2 bg-stone-100 rounded-full overflow-hidden">
                                        <div className={`h-full rounded-full ${item.color}`} style={{ width: `${item.pct}%` }} />
                                    </div>
                                </div>
                            ))}
                        </div>
                        <div className="mt-5 pt-4 border-t border-stone-100 text-[11px] text-stone-400">
                            64.7% of responses are HIGH confidence — the agent answers autonomously.
                        </div>
                    </div>

                    {/* Outcome Breakdown */}
                    <div className="bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-5">Resolution Outcomes</h3>
                        <div className="space-y-3">
                            {outcomeBreakdown.map((item) => (
                                <div key={item.label} className="flex items-center justify-between py-2 border-b border-stone-50 last:border-0">
                                    <div className="flex items-center gap-2.5">
                                        <span className="text-base">{item.icon}</span>
                                        <span className="text-[13px] text-stone-700 font-medium">{item.label}</span>
                                    </div>
                                    <div className="flex items-center gap-3">
                                        <div className="w-24 h-1.5 bg-stone-100 rounded-full overflow-hidden">
                                            <div className="h-full rounded-full bg-stone-400" style={{ width: `${item.pct}%` }} />
                                        </div>
                                        <span className="text-xs text-stone-500 font-semibold w-12 text-right">{item.pct}%</span>
                                        <span className="text-[10px] text-stone-400 w-10 text-right">{item.count.toLocaleString()}</span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

                {/* Bottom row: Weekly Trend + Top Escalation Reasons */}
                <div className="grid grid-cols-5 gap-6">

                    {/* Weekly Trend */}
                    <div className="col-span-3 bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-5">Weekly Volume</h3>
                        <div className="flex items-end gap-3 h-44">
                            {weeklyTrend.map((d) => {
                                const total = d.answered + d.escalated;
                                const answeredPct = (d.answered / total) * 100;
                                return (
                                    <div key={d.day} className="h-full flex-1 flex flex-col items-center justify-end gap-1.5">
                                        <span className="text-[10px] font-semibold text-stone-500">{total}</span>
                                        <div className="w-full flex flex-col" style={{ height: `${(total / maxWeekly) * 100}%`, minHeight: 4 }}>
                                            <div className="w-full bg-stone-900 rounded-t-md flex-1" style={{ flex: answeredPct }} />
                                            <div className="w-full bg-red-400 rounded-b-md" style={{ flex: 100 - answeredPct }} />
                                        </div>
                                        <span className="text-[10px] font-medium text-stone-400">{d.day}</span>
                                    </div>
                                );
                            })}
                        </div>
                        <div className="mt-4 flex items-center gap-4 text-[10px] text-stone-400">
                            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-sm bg-stone-900" /> Answered</span>
                            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-sm bg-red-400" /> Escalated</span>
                        </div>
                    </div>

                    {/* Top Escalation Reasons */}
                    <div className="col-span-2 bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-4">Top Escalation Reasons</h3>
                        <div className="space-y-3">
                            {topEscalationReasons.map((item, i) => (
                                <div key={item.reason} className="flex items-start gap-2.5">
                                    <span className="text-[10px] font-bold text-stone-400 mt-0.5 w-4 shrink-0">{i + 1}</span>
                                    <div className="flex-1 min-w-0">
                                        <p className="text-xs text-stone-700 font-medium">{item.reason}</p>
                                        <p className="text-[10px] text-stone-400 mt-0.5">{item.count} escalations</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
