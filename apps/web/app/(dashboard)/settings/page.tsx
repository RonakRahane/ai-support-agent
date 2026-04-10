'use client';

import { useState } from 'react';
import { Key, Brain, Shield, Bell, Globe, Eye, EyeOff, Check, AlertTriangle } from 'lucide-react';
import TopBar from '../../components/layout/TopBar';

const models = [
    { id: 'gpt-4o', label: 'GPT-4o', provider: 'OpenAI', desc: 'Best quality — recommended' },
    { id: 'gpt-4o-mini', label: 'GPT-4o Mini', provider: 'OpenAI', desc: 'Fast & cheap for simple queries' },
    { id: 'claude-3.5-sonnet', label: 'Claude 3.5 Sonnet', provider: 'Anthropic', desc: 'Strong reasoning & safety' },
    { id: 'claude-3.5-haiku', label: 'Claude 3.5 Haiku', provider: 'Anthropic', desc: 'Fastest Anthropic model' },
];

const policies = [
    { id: 'no_legal', label: 'Block legal advice', desc: 'Refuse questions about lawsuits, attorneys, or legal action', enabled: true },
    { id: 'refund_limit', label: 'Refund abuse detection', desc: 'Escalate users with 3+ refund requests', enabled: true },
    { id: 'competitor_neutral', label: 'Competitor neutrality', desc: 'Never mention or compare with competitors', enabled: true },
    { id: 'brand_tone', label: 'Brand tone enforcement', desc: 'Auto-rewrite responses that don\'t match brand voice', enabled: false },
    { id: 'pii_blocking', label: 'PII detection', desc: 'Block responses that might expose personal data', enabled: true },
    { id: 'medical_block', label: 'Block medical advice', desc: 'Refuse any health or medical guidance', enabled: false },
];

export default function SettingsPage() {
    const [apiKey, setApiKey] = useState('');
    const [showKey, setShowKey] = useState(false);
    const [selectedModel, setSelectedModel] = useState('gpt-4o');
    const [policyStates, setPolicyStates] = useState<Record<string, boolean>>(
        Object.fromEntries(policies.map((p) => [p.id, p.enabled]))
    );
    const [highThreshold, setHighThreshold] = useState('0.8');
    const [medThreshold, setMedThreshold] = useState('0.5');
    const [savedMsg, setSavedMsg] = useState('');

    const togglePolicy = (id: string) => {
        setPolicyStates((prev) => ({ ...prev, [id]: !prev[id] }));
    };

    const handleSave = () => {
        setSavedMsg('Settings saved successfully');
        setTimeout(() => setSavedMsg(''), 3000);
    };

    return (
        <>
            <TopBar title="" subtitle="" actions={
                <button onClick={handleSave} className="flex items-center gap-1.5 px-4 py-1.5 bg-button text-button-text rounded-xl text-xs font-semibold hover:opacity-90 transition-colors">
                    <Check size={13} />
                    Save Changes
                </button>
            } />

            <div className="px-4 md:px-8 pb-12 pt-6 max-w-4xl mx-auto space-y-6">
                
                {/* Midday Header */}
                <div className="mb-8 pt-2">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Settings
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Configure your agent's behavior, model, and policies.</p>
                </div>

                {savedMsg && (
                    <div className="flex items-center gap-2 px-4 py-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-700 font-medium">
                        <Check size={14} />
                        {savedMsg}
                    </div>
                )}

                {/* API Key */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <Key size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">API Key</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Your LLM provider API key. Stored locally — never sent to our servers.</p>

                    <div className="flex gap-2.5">
                        <div className="flex-1 flex items-center gap-2 px-3 border border-ghost rounded-xl bg-surface-hover focus-within:border-subtle focus-within:ring-2 focus-within:ring-ghost transition-all">
                            <input
                                type={showKey ? 'text' : 'password'}
                                placeholder="sk-..."
                                value={apiKey}
                                onChange={(e) => setApiKey(e.target.value)}
                                className="flex-1 border-none outline-none bg-transparent py-2.5 text-[13px] text-muted placeholder:text-muted font-mono"
                            />
                            <button onClick={() => setShowKey(!showKey)} className="text-muted hover:text-muted transition-colors">
                                {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
                            </button>
                        </div>
                    </div>
                    <p className="text-[10px] text-muted mt-2 flex items-center gap-1">
                        <Shield size={10} />
                        Key is saved to localStorage only. BYOK — Bring Your Own Key.
                    </p>
                </section>

                {/* Model Selector */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <Brain size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">LLM Model</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Select the language model for generating responses.</p>

                    <div className="grid grid-cols-2 gap-2.5">
                        {models.map((model) => (
                            <button
                                key={model.id}
                                onClick={() => setSelectedModel(model.id)}
                                className={`text-left p-3.5 rounded-xl border transition-all ${selectedModel === model.id
                                    ? 'border-stone-900 bg-surface-hover ring-1 ring-stone-300'
                                    : 'border-ghost hover:border-ghost hover:bg-surface-hover'
                                    }`}
                            >
                                <div className="flex items-center justify-between mb-0.5">
                                    <span className="text-[13px] font-semibold text-foreground">{model.label}</span>
                                    {selectedModel === model.id && <Check size={14} className="text-foreground" />}
                                </div>
                                <span className="text-[10px] text-muted">{model.provider} — {model.desc}</span>
                            </button>
                        ))}
                    </div>
                </section>

                {/* Confidence Thresholds */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <AlertTriangle size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">Confidence Thresholds</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Control when the agent answers, asks clarification, or escalates.</p>

                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <label className="block text-xs font-medium text-muted mb-1.5">HIGH threshold (auto-answer above)</label>
                            <input
                                type="number"
                                step="0.05"
                                min="0"
                                max="1"
                                value={highThreshold}
                                onChange={(e) => setHighThreshold(e.target.value)}
                                className="w-full px-3 py-2.5 border border-ghost rounded-xl bg-surface-hover text-[13px] outline-none focus:border-subtle focus:ring-2 focus:ring-ghost"
                            />
                            <p className="text-[10px] text-muted mt-1">Confidence ≥ {highThreshold} → answer directly</p>
                        </div>
                        <div>
                            <label className="block text-xs font-medium text-muted mb-1.5">MEDIUM threshold (clarify above, escalate below)</label>
                            <input
                                type="number"
                                step="0.05"
                                min="0"
                                max="1"
                                value={medThreshold}
                                onChange={(e) => setMedThreshold(e.target.value)}
                                className="w-full px-3 py-2.5 border border-ghost rounded-xl bg-surface-hover text-[13px] outline-none focus:border-subtle focus:ring-2 focus:ring-ghost"
                            />
                            <p className="text-[10px] text-muted mt-1">Confidence &lt; {medThreshold} → escalate to human</p>
                        </div>
                    </div>

                    <div className="mt-4 pt-3 border-t border-ghost">
                        <div className="flex items-center gap-2">
                            <div className="flex-1 h-2.5 rounded-full overflow-hidden flex">
                                <div className="bg-red-400" style={{ width: `${parseFloat(medThreshold) * 100}%` }} />
                                <div className="bg-amber-400" style={{ width: `${(parseFloat(highThreshold) - parseFloat(medThreshold)) * 100}%` }} />
                                <div className="bg-emerald-500" style={{ width: `${(1 - parseFloat(highThreshold)) * 100}%` }} />
                            </div>
                        </div>
                        <div className="flex justify-between mt-1.5 text-[10px] text-muted">
                            <span>0.0 — Escalate</span>
                            <span>{medThreshold} — Clarify</span>
                            <span>{highThreshold} — Answer</span>
                            <span>1.0</span>
                        </div>
                    </div>
                </section>

                {/* Policy Engine */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <Shield size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">Policy Engine</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Toggle safety policies that protect your brand and customers.</p>

                    <div className="divide-y divide-ghost">
                        {policies.map((policy) => (
                            <div key={policy.id} className="flex items-center justify-between py-3.5">
                                <div>
                                    <p className="text-[13px] text-muted font-medium">{policy.label}</p>
                                    <p className="text-[11px] text-muted mt-0.5">{policy.desc}</p>
                                </div>
                                <button
                                    onClick={() => togglePolicy(policy.id)}
                                    className={`relative w-10 h-5.5 rounded-full transition-colors ${policyStates[policy.id] ? 'bg-foreground hover:opacity-90' : 'bg-stone-200'}`}
                                    style={{ width: 40, height: 22 }}
                                >
                                    <span
                                        className="absolute top-0.5 left-0.5 w-4.5 h-4.5 bg-surface rounded-full shadow-sm transition-transform"
                                        style={{
                                            width: 18, height: 18,
                                            transform: policyStates[policy.id] ? 'translateX(18px)' : 'translateX(0)',
                                        }}
                                    />
                                </button>
                            </div>
                        ))}
                    </div>
                </section>

                {/* Notifications */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <Bell size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">Notifications</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Configure when to receive alerts.</p>

                    <div className="space-y-3">
                        {[
                            { label: 'Notify on every escalation', desc: 'Get an alert whenever the agent escalates a ticket' },
                            { label: 'Weekly knowledge gap report', desc: 'Summary of unanswered topics each Monday' },
                            { label: 'Cost threshold alert', desc: 'Alert when daily LLM spend exceeds $10' },
                        ].map((item) => (
                            <label key={item.label} className="flex items-start gap-3 cursor-pointer">
                                <input type="checkbox" defaultChecked className="mt-0.5 w-3.5 h-3.5 accent-stone-900 rounded" />
                                <div>
                                    <p className="text-[13px] text-muted font-medium">{item.label}</p>
                                    <p className="text-[11px] text-muted">{item.desc}</p>
                                </div>
                            </label>
                        ))}
                    </div>
                </section>

                {/* Embed */}
                <section className="bg-surface border border-ghost rounded-xl p-8">
                    <div className="flex items-center gap-2 mb-1.5">
                        <Globe size={15} className="text-muted" />
                        <h2 className="text-sm font-medium tracking-tight text-foreground">Embed Widget</h2>
                    </div>
                    <p className="text-xs text-muted mb-5">Copy this snippet to add the chat widget to your website.</p>

                    <div className="bg-foreground hover:opacity-90 rounded-xl p-4 font-mono text-[12px] text-muted leading-relaxed overflow-x-auto">
                        <span className="text-muted">{'<!-- AI Support Widget -->'}</span>
                        <br />
                        <span className="text-emerald-400">{'<script'}</span>
                        <span className="text-amber-400">{' src'}</span>
                        <span className="text-muted">{'="'}</span>
                        <span className="text-blue-400">{'https://your-domain.com/widget.js'}</span>
                        <span className="text-muted">{'"'}</span>
                        <br />
                        <span className="text-amber-400">{'  data-agent-id'}</span>
                        <span className="text-muted">{'="'}</span>
                        <span className="text-blue-400">{'YOUR_AGENT_ID'}</span>
                        <span className="text-muted">{'"'}</span>
                        <br />
                        <span className="text-amber-400">{'  defer'}</span>
                        <span className="text-emerald-400">{'>'}</span>
                        <span className="text-emerald-400">{'</script>'}</span>
                    </div>
                </section>
            </div>
        </>
    );
}
