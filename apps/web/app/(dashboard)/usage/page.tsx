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
            <TopBar title="Usage" subtitle="Monitor your agent's performance and consumption." />
            <div className="p-7 space-y-6">
                <div className="grid grid-cols-4 gap-4">
                    {usageStats.map((stat) => (
                        <div key={stat.label} className="bg-white border border-stone-200 rounded-xl p-5">
                            <p className="text-xs text-stone-400 font-medium mb-1">{stat.label}</p>
                            <div className="flex items-baseline gap-2">
                                <p className="text-2xl font-bold text-stone-900">{stat.value}</p>
                                <span className={`text-[11px] font-semibold ${stat.up ? 'text-emerald-600' : 'text-blue-600'}`}>{stat.change}</span>
                            </div>
                        </div>
                    ))}
                </div>

                <div className="grid grid-cols-5 gap-6">
                    <div className="col-span-3 bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-5">Messages per day</h3>
                        <div className="flex items-end gap-3 h-40">
                            {dailyUsage.map((d) => (
                                <div key={d.day} className="flex-1 flex flex-col items-center gap-1.5">
                                    <span className="text-[10px] font-semibold text-stone-500">{d.messages}</span>
                                    <div className="w-full bg-stone-900 rounded-t-md transition-all" style={{ height: `${(d.messages / maxMsg) * 100}%`, minHeight: 4 }} />
                                    <span className="text-[10px] font-medium text-stone-400">{d.day}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    <div className="col-span-2 bg-white border border-stone-200 rounded-xl p-6">
                        <h3 className="text-sm font-semibold text-stone-900 mb-4">Top queries</h3>
                        <div className="space-y-3">
                            {topQueries.map((q, i) => (
                                <div key={q.query} className="flex items-start gap-2.5">
                                    <span className="text-[10px] font-bold text-stone-400 mt-0.5 w-4 shrink-0">{i + 1}</span>
                                    <div className="flex-1 min-w-0">
                                        <p className="text-xs text-stone-700 font-medium truncate">{q.query}</p>
                                        <div className="flex items-center gap-2 mt-0.5">
                                            <span className="text-[10px] text-stone-400">{q.count} asks</span>
                                            <span className="text-[10px] text-emerald-600 font-medium">{((q.resolved / q.count) * 100).toFixed(0)}% resolved</span>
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
