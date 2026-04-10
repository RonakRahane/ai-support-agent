'use client';

import TopBar from '../../components/layout/TopBar';

const usageStats = [
    { label: 'Total conversations', value: '1,284', change: '+12%', up: true },
    { label: 'Messages sent', value: '8,432', change: '+18%', up: true },
    { label: 'Avg. response time', value: '1.2s', change: '-8%', up: false },
    { label: 'Resolution rate', value: '87%', change: '+3%', up: true },
];

const dailyUsage = [
    { day: 'Mon', messages: 1240 },
    { day: 'Tue', messages: 1380 },
    { day: 'Wed', messages: 1520 },
    { day: 'Thu', messages: 1090 },
    { day: 'Fri', messages: 1450 },
    { day: 'Sat', messages: 680 },
    { day: 'Sun', messages: 520 },
];

const topQueries = [
    { query: 'How do I reset my password?', count: 124, resolved: 118 },
    { query: 'What are your business hours?', count: 96, resolved: 96 },
    { query: 'How to cancel subscription?', count: 87, resolved: 79 },
    { query: 'Refund policy', count: 72, resolved: 65 },
    { query: 'API documentation', count: 58, resolved: 42 },
];

const maxMsg = Math.max(...dailyUsage.map((d) => d.messages));

export default function UsagePage() {
    return (
        <>
            <TopBar title="" subtitle="" />
            <div className="px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto space-y-6">
                {/* Midday Header */}
                <div className="mb-6 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Usage Metrics
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Monitor your agent's performance and consumption.</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                    {usageStats.map((stat) => (
                        <div key={stat.label} className="bg-surface border border-ghost rounded-xl p-6 shadow-sm">
                            <p className="text-xs text-muted font-medium uppercase tracking-wider mb-2">{stat.label}</p>
                            <div className="flex items-baseline gap-2">
                                <p className="text-[28px] font-medium tracking-tight text-foreground">{stat.value}</p>
                                <span className={`text-[12px] font-medium ${stat.up ? 'text-emerald-500 bg-emerald-500/10' : 'text-blue-500 bg-blue-500/10'} px-1.5 py-0.5 rounded-xl`}>{stat.change}</span>
                            </div>
                        </div>
                    ))}
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 mt-8">
                    <div className="col-span-1 lg:col-span-3 bg-surface border border-ghost rounded-xl p-8 shadow-sm">
                        <h3 className="text-sm font-medium tracking-tight text-foreground mb-8">Messages per day</h3>
                        <div className="flex items-end gap-3 h-48 border-b border-ghost pb-px">
                            {dailyUsage.map((d) => (
                                <div key={d.day} className="flex-1 flex flex-col items-center gap-2 group cursor-crosshair">
                                    <span className="text-[11px] font-mono text-muted opacity-0 group-hover:opacity-100 transition-opacity mb-1">{d.messages}</span>
                                    <div className="w-full bg-foreground/20 group-hover:bg-foreground rounded-t-[4px] transition-all" style={{ height: `${(d.messages / maxMsg) * 100}%`, minHeight: 4 }} />
                                    <span className="text-[12px] font-medium text-muted mt-2">{d.day}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    <div className="col-span-1 lg:col-span-2 bg-surface border border-ghost rounded-xl p-8 shadow-sm">
                        <h3 className="text-sm font-medium tracking-tight text-foreground mb-6">Top queries</h3>
                        <div className="space-y-4">
                            {topQueries.map((q, i) => (
                                <div key={q.query} className="flex items-start gap-4">
                                    <span className="text-[12px] font-mono text-muted mt-0.5 w-4 shrink-0 opacity-50">{i + 1}</span>
                                    <div className="flex-1 min-w-0">
                                        <p className="text-[13px] text-foreground font-medium truncate">{q.query}</p>
                                        <div className="flex items-center justify-between mt-1.5">
                                            <span className="text-[11px] font-mono text-muted">{q.count} asks</span>
                                            <span className="text-[11px] font-mono text-emerald-500">{((q.resolved / q.count) * 100).toFixed(0)}% resolved</span>
                                        </div>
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
