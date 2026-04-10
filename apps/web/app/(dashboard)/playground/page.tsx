'use client';

import { useState, useCallback, useEffect } from 'react';
import TopBar from '../../components/layout/TopBar';
import ChatWidget from '../../components/ChatWidget';
import { usePersistedState, WIDGET_CONFIG_KEY } from '../../hooks/usePersistedState';
import {
    Settings, Palette, Hexagon, Sparkles, Image as ImageIcon,
    MessageCircle, ArrowUp, Smile, LayoutGrid, Layers, Upload,
    Copy, Check, Code2, Eye, X
} from 'lucide-react';

type Shape = 'circle' | 'squircle' | 'flower' | 'stamp';
type Style = 'solid' | 'gradient' | 'noise' | 'glass' | 'image';
type IconType = 'smiley' | 'arrow-up' | 'chat' | 'grid' | 'lines' | 'custom' | 'none';
type BgType = 'light' | 'dark' | 'mesh';

// ─── Shape clip-paths ───────────────────────────────────────────
const CLIP_PATHS: Record<Shape, string> = {
    circle: 'circle(50% at 50% 50%)',
    squircle: 'polygon(50% 0%, 93% 7%, 100% 50%, 93% 93%, 50% 100%, 7% 93%, 0% 50%, 7% 7%)',
    flower: 'polygon(50% 0%, 65% 15%, 85% 5%, 85% 25%, 100% 40%, 90% 55%, 100% 75%, 80% 80%, 70% 100%, 55% 85%, 35% 100%, 25% 80%, 5% 80%, 15% 60%, 0% 40%, 15% 30%, 5% 10%, 25% 15%)',
    stamp: 'polygon(10% 0%, 20% 5%, 30% 0%, 40% 5%, 50% 0%, 60% 5%, 70% 0%, 80% 5%, 90% 0%, 95% 10%, 100% 20%, 95% 30%, 100% 40%, 95% 50%, 100% 60%, 95% 70%, 100% 80%, 95% 90%, 90% 100%, 80% 95%, 70% 100%, 60% 95%, 50% 100%, 40% 95%, 30% 100%, 20% 95%, 10% 100%, 5% 90%, 0% 80%, 5% 70%, 0% 60%, 5% 50%, 0% 40%, 5% 30%, 0% 20%, 5% 10%)',
};

// ─── SVG Noise filter (injected once) ───────────────────────────
function NoiseFilter() {
    return (
        <svg className="absolute w-0 h-0" aria-hidden="true">
            <defs>
                <filter id="noiseFilter">
                    <feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" stitchTiles="stitch" />
                    <feColorMatrix type="saturate" values="0" />
                </filter>
            </defs>
        </svg>
    );
}

export default function PlaygroundPage() {
    // ─── Persisted config state (survives refresh) ───
    const [shape, setShape] = usePersistedState<Shape>('wc_shape', 'flower');
    const [style, setStyle] = usePersistedState<Style>('wc_style', 'noise');
    const [color1, setColor1] = usePersistedState('wc_color1', '#a855f7');
    const [color2, setColor2] = usePersistedState('wc_color2', '#3b82f6');
    const [icon, setIcon] = usePersistedState<IconType>('wc_icon', 'chat');
    const [iconColor, setIconColor] = usePersistedState('wc_iconColor', '#ffffff');
    const [size, setSize] = usePersistedState('wc_size', 72);
    const [hasRings, setHasRings] = usePersistedState('wc_rings', false);
    const [shadow, setShadow] = usePersistedState('wc_shadow', true);
    const [greeting, setGreeting] = usePersistedState('wc_greeting', 'Hi there 👋 How can I help you today?');

    // ─── Ephemeral UI state (resets on refresh, that's fine) ───
    const [previewBg, setPreviewBg] = useState<BgType>('mesh');
    const [customIconUrl, setCustomIconUrl] = usePersistedState<string | null>('wc_customIcon', null);
    const [customBgUrl, setCustomBgUrl] = usePersistedState<string | null>('wc_customBg', null);
    const [copied, setCopied] = useState(false);
    const [tab, setTab] = useState<'preview' | 'embed'>('preview');
    const [showChat, setShowChat] = useState(false);

    // ─── Sync full config to WIDGET_CONFIG_KEY for landing page ───
    useEffect(() => {
        try {
            const config = { shape, style, color1, color2, icon, iconColor, size, hasRings, shadow, greeting, customIconUrl, customBgUrl };
            localStorage.setItem(WIDGET_CONFIG_KEY, JSON.stringify(config));
        } catch { /* storage unavailable */ }
    }, [shape, style, color1, color2, icon, iconColor, size, hasRings, shadow, greeting, customIconUrl, customBgUrl]);

    // Convert uploaded file to base64 data URL for persistence
    const fileToDataUrl = (file: File): Promise<string> =>
        new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result as string);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });

    const handleIconUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (file) {
            const dataUrl = await fileToDataUrl(file);
            setCustomIconUrl(dataUrl);
            setIcon('custom');
        }
    };

    const handleBgUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (file) {
            const dataUrl = await fileToDataUrl(file);
            setCustomBgUrl(dataUrl);
            setStyle('image');
        }
    };

    // ─── Background style for the widget ───────────────────────
    const getWidgetBg = (): React.CSSProperties => {
        if (style === 'solid') return { background: color1 };
        if (style === 'gradient' || style === 'noise')
            return { background: `linear-gradient(135deg, ${color1}, ${color2})` };
        if (style === 'glass')
            return { background: `${color1}33`, backdropFilter: 'blur(16px)', border: `1px solid ${color1}44` };
        if (style === 'image' && customBgUrl)
            return { backgroundImage: `url(${customBgUrl})`, backgroundSize: 'cover', backgroundPosition: 'center' };
        if (style === 'image')
            return { background: '#e4e4e7' };
        return {};
    };

    // ─── Render icon ───────────────────────────────────────────
    const renderIcon = (scaledSize: number) => {
        const is = scaledSize * 0.45;
        switch (icon) {
            case 'smiley':
                return <Smile color={iconColor} size={is} strokeWidth={2.2} />;
            case 'arrow-up':
                return <ArrowUp color={iconColor} size={is} strokeWidth={2.5} />;
            case 'chat':
                return <MessageCircle color={iconColor} size={is} strokeWidth={2.2} />;
            case 'grid':
                return <LayoutGrid color={iconColor} size={is} strokeWidth={2.2} />;
            case 'lines':
                return (
                    <svg viewBox="0 0 24 24" fill={iconColor} style={{ width: is, height: is }}>
                        <rect x="5" y="4" width="14" height="1.5" rx="0.5" />
                        <rect x="5" y="7.5" width="14" height="1.5" rx="0.5" />
                        <rect x="5" y="11" width="14" height="1.5" rx="0.5" />
                        <rect x="5" y="14.5" width="14" height="1.5" rx="0.5" />
                        <rect x="5" y="18" width="14" height="1.5" rx="0.5" />
                    </svg>
                );
            case 'custom':
                return customIconUrl
                    ? <img src={customIconUrl} alt="Custom" style={{ width: is * 1.3, height: is * 1.3, objectFit: 'contain', pointerEvents: 'none' }} />
                    : <Upload color={iconColor} size={is * 0.9} />;
            default:
                return null;
        }
    };

    // ─── Widget component (reusable for center + floating) ─────
    const Widget = ({ s, interactive }: { s: number; interactive?: boolean }) => (
        <div
            className={interactive ? 'cursor-pointer transition-transform hover:scale-105 active:scale-95' : ''}
            style={{
                width: s,
                height: s,
                position: 'relative',
                filter: shadow ? 'drop-shadow(0 8px 24px rgba(0,0,0,0.18))' : 'none',
            }}
        >
            {/* Concentric Rings */}
            {hasRings && (
                <>
                    <div
                        className="absolute inset-0 animate-ping-slow"
                        style={{
                            clipPath: CLIP_PATHS[shape],
                            background: `${color1}22`,
                            transform: 'scale(1.5)',
                        }}
                    />
                    <div
                        className="absolute inset-0 animate-ping-slower"
                        style={{
                            clipPath: CLIP_PATHS[shape],
                            background: `${color1}11`,
                            transform: 'scale(2)',
                        }}
                    />
                </>
            )}

            {/* Widget body */}
            <div
                style={{
                    width: '100%',
                    height: '100%',
                    clipPath: CLIP_PATHS[shape],
                    ...getWidgetBg(),
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    position: 'relative',
                    overflow: 'hidden',
                }}
            >
                {/* Noise overlay */}
                {style === 'noise' && (
                    <div
                        style={{
                            position: 'absolute',
                            inset: 0,
                            filter: 'url(#noiseFilter)',
                            opacity: 0.15,
                            mixBlendMode: 'overlay',
                        }}
                    />
                )}
                {renderIcon(s)}
            </div>
        </div>
    );

    // ─── Embed code generation ─────────────────────────────────
    const hostUrl = typeof window !== 'undefined' ? window.location.origin : 'https://yourdomain.com';
    const embedCode = `<script>
  window.AgentConfig = {
    agentId: "YOUR_AGENT_ID",
    shape: "${shape}",
    style: "${style}",
    color1: "${color1}",
    color2: "${color2}",
    icon: "${icon}",
    iconColor: "${iconColor}",
    size: ${size},
    shadow: ${shadow},
    rings: ${hasRings},
    greeting: "${greeting}"
  };
</script>
<script src="${hostUrl}/widget.js" async></script>`;

    const copyEmbed = useCallback(() => {
        navigator.clipboard.writeText(embedCode);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    }, [embedCode]);

    // ─── Section component ─────────────────────────────────────
    const Section = ({ icon: Icon, label, children }: { icon: React.ElementType; label: string; children: React.ReactNode }) => (
        <div className="space-y-3">
            <label className="text-[11px] font-medium text-muted uppercase tracking-wider flex items-center gap-1.5 focus:outline-none">
                <Icon size={13} strokeWidth={1.5} />
                {label}
            </label>
            {children}
        </div>
    );

    // ─── Grid button ───────────────────────────────────────────
    const GridBtn = ({ active, onClick, children, className = '' }: { active: boolean; onClick: () => void; children: React.ReactNode; className?: string }) => (
        <button
            onClick={onClick}
            className={`px-2.5 py-[7px] rounded-xl text-[11.5px] uppercase tracking-wide border transition-all font-medium ${className} ${active
                ? 'bg-surface-hover text-foreground border-subtle shadow-sm shadow-black/5'
                : 'bg-surface text-muted border-ghost hover:border-subtle hover:text-foreground'
                }`}
        >
            {children}
        </button>
    );

    // ─── Toggle ────────────────────────────────────────────────
    const Toggle = ({ label, on, onToggle }: { label: string; on: boolean; onToggle: () => void }) => (
        <div className="flex items-center justify-between">
            <span className="text-[12px] text-muted">{label}</span>
            <button
                onClick={onToggle}
                className={`w-9 h-[18px] rounded-full transition-colors relative border ${on ? 'bg-button border-button' : 'bg-surface-hover border-ghost'}`}
            >
                <div className={`w-3.5 h-3.5 bg-button-text rounded-full absolute top-[1px] transition-transform shadow-sm ${on ? 'translate-x-[18px]' : 'translate-x-[2px]'}`} />
            </button>
        </div>
    );

    return (
        <>
            <TopBar title="" subtitle="" />
            <NoiseFilter />

            <div className="flex flex-col flex-1 px-4 md:px-8 pb-12 pt-6 max-w-5xl mx-auto w-full h-full">
                {/* Midday Header */}
                <div className="mb-6 pt-2 shrink-0">
                    <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                        Playground
                    </h1>
                    <p className="text-[13px] text-muted mt-1 font-medium">Design and personalize your support widget.</p>
                </div>

                <div className="grid grid-cols-12 gap-6 flex-1 min-h-0">
                    {/* ─── Left Panel: Controls ──────────────────────── */}
                    <div className="col-span-12 lg:col-span-4 bg-surface border border-ghost rounded-xl flex flex-col shadow-sm overflow-hidden min-h-0">
                        <div className="p-6 space-y-8 flex-1 overflow-y-auto">

                        {/* Shape */}
                        <Section icon={Hexagon} label="Shape">
                            <div className="grid grid-cols-2 gap-1.5">
                                {(['circle', 'squircle', 'flower', 'stamp'] as Shape[]).map(s => (
                                    <GridBtn key={s} active={shape === s} onClick={() => setShape(s)}>{s}</GridBtn>
                                ))}
                            </div>
                        </Section>

                        {/* Style */}
                        <Section icon={Sparkles} label="Style">
                            <div className="grid grid-cols-3 gap-1.5">
                                {(['solid', 'gradient', 'noise', 'glass', 'image'] as Style[]).map(s => (
                                    <GridBtn key={s} active={style === s} onClick={() => setStyle(s)}>{s}</GridBtn>
                                ))}
                            </div>
                            {style === 'image' && (
                                <label className="flex items-center justify-center w-full px-3 py-2 text-[11px] border border-dashed border-ghost rounded-xl cursor-pointer hover:bg-surface-hover transition-colors mt-2">
                                    <Upload size={13} className="mr-1.5 text-muted" />
                                    <span className="text-muted">{customBgUrl ? 'Change Image' : 'Upload Background'}</span>
                                    <input type="file" accept="image/*" className="hidden" onChange={handleBgUpload} />
                                </label>
                            )}
                        </Section>

                        {/* Colors */}
                        <Section icon={Palette} label="Colors">
                            <div className="flex gap-3">
                                <div className="flex-1 space-y-1">
                                    <label className="text-[10px] text-muted">Primary</label>
                                    <div className="flex items-center gap-1.5">
                                        <input type="color" value={color1} onChange={e => setColor1(e.target.value)} className="w-7 h-7 rounded cursor-pointer border-0 p-0" />
                                        <input type="text" value={color1} onChange={e => setColor1(e.target.value)} className="w-25 text-[10px] border border-ghost rounded px-2 py-1.5 focus:outline-none focus:border-subtle uppercase font-mono" />
                                    </div>
                                </div>
                                {(style === 'gradient' || style === 'noise') && (
                                    <div className="flex-1 space-y-1">
                                        <label className="text-[10px] text-muted">Secondary</label>
                                        <div className="flex items-center gap-1.5">
                                            <input type="color" value={color2} onChange={e => setColor2(e.target.value)} className="w-7 h-7 rounded cursor-pointer border-0 p-0" />
                                            <input type="text" value={color2} onChange={e => setColor2(e.target.value)} className="w-25 text-[10px] border border-ghost rounded px-2 py-1.5 focus:outline-none focus:border-subtle uppercase font-mono" />
                                        </div>
                                    </div>
                                )}
                            </div>
                        </Section>

                        {/* Icon */}
                        <Section icon={ImageIcon} label="Icon">
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-1.5">
                                {(['smiley', 'arrow-up', 'chat', 'grid', 'lines', 'custom', 'none'] as IconType[]).map(i => (
                                    <GridBtn key={i} active={icon === i} onClick={() => setIcon(i)} className="flex items-center justify-center !px-1">
                                        {i === 'smiley' && <Smile size={14} />}
                                        {i === 'arrow-up' && <ArrowUp size={14} />}
                                        {i === 'chat' && <MessageCircle size={14} />}
                                        {i === 'grid' && <LayoutGrid size={14} />}
                                        {i === 'lines' && (
                                            <svg viewBox="0 0 24 24" fill="currentColor" className="w-3.5 h-3.5">
                                                <rect x="5" y="5" width="14" height="1.5" rx="0.5" />
                                                <rect x="5" y="9" width="14" height="1.5" rx="0.5" />
                                                <rect x="5" y="13" width="14" height="1.5" rx="0.5" />
                                                <rect x="5" y="17" width="14" height="1.5" rx="0.5" />
                                            </svg>
                                        )}
                                        {i === 'custom' && <Upload size={14} />}
                                        {i === 'none' && <span className="text-[10px]">∅</span>}
                                    </GridBtn>
                                ))}
                            </div>

                            {icon === 'custom' && (
                                <label className="flex items-center justify-center w-full px-3 py-2 text-[11px] border border-dashed border-ghost rounded-xl cursor-pointer hover:bg-surface-hover transition-colors mt-2">
                                    <Upload size={13} className="mr-1.5 text-muted" />
                                    <span className="text-muted">{customIconUrl ? 'Change Icon' : 'Upload Icon'}</span>
                                    <input type="file" accept="image/*" className="hidden" onChange={handleIconUpload} />
                                </label>
                            )}

                            {icon !== 'none' && icon !== 'custom' && (
                                <div className="flex items-center gap-2 mt-2">
                                    <span className="text-[10px] text-muted">Icon Color</span>
                                    <input type="color" value={iconColor} onChange={e => setIconColor(e.target.value)} className="w-5 h-5 rounded cursor-pointer border-0 p-0" />
                                </div>
                            )}
                        </Section>

                        {/* Size & Effects */}
                        <Section icon={Layers} label="Effects & Size">
                            <div className="space-y-1">
                                <div className="flex justify-between">
                                    <span className="text-[10px] text-muted">Size</span>
                                    <span className="text-[10px] text-muted font-mono">{size}px</span>
                                </div>
                                <input
                                    type="range" min="40" max="120" value={size}
                                    onChange={e => setSize(Number(e.target.value))}
                                    className="w-full accent-stone-900"
                                />
                            </div>
                            <div className="space-y-2.5 pt-1">
                                <Toggle label="Concentric Rings" on={hasRings} onToggle={() => setHasRings(!hasRings)} />
                                <Toggle label="Drop Shadow" on={shadow} onToggle={() => setShadow(!shadow)} />
                            </div>
                        </Section>

                        {/* Preview Background */}
                        <Section icon={Eye} label="Preview Background">
                            <div className="grid grid-cols-3 gap-1.5">
                                {(['light', 'dark', 'mesh'] as BgType[]).map(bg => (
                                    <GridBtn key={bg} active={previewBg === bg} onClick={() => setPreviewBg(bg)}>{bg}</GridBtn>
                                ))}
                            </div>
                        </Section>
                    </div>
                </div>

                {/* ─── Right Panel: Preview + Embed ──────────────── */}
                <div className="col-span-12 lg:col-span-8 bg-surface border border-ghost rounded-xl flex flex-col min-w-0 shadow-sm overflow-hidden">
                    {/* Tab bar */}
                    <div className="flex border-b border-ghost bg-surface px-6 pt-2 shrink-0">
                        <button
                            onClick={() => setTab('preview')}
                            className={`flex items-center gap-1.5 px-4 py-2.5 text-[12px] font-medium border-b-[2px] transition-colors ${tab === 'preview'
                                ? 'border-foreground text-foreground'
                                : 'border-transparent text-muted hover:text-foreground'
                                }`}
                        >
                            <Eye size={14} /> Preview
                        </button>
                        <button
                            onClick={() => setTab('embed')}
                            className={`flex items-center gap-1.5 px-4 py-2.5 text-[12px] font-medium border-b-[2px] transition-colors ${tab === 'embed'
                                ? 'border-foreground text-foreground'
                                : 'border-transparent text-muted hover:text-foreground'
                                }`}
                        >
                            <Code2 size={14} /> Embed Code
                        </button>
                    </div>

                    {tab === 'preview' ? (
                        /* ─── Preview Area ─────────────────────────── */
                        <div className={`flex-1 relative flex items-center justify-center overflow-hidden transition-colors duration-500 rounded-b-xl ${previewBg === 'light' ? 'bg-base' :
                            previewBg === 'dark' ? 'bg-foreground hover:opacity-90' :
                                ''
                            }`}
                            style={previewBg === 'mesh' ? {
                                background: 'linear-gradient(135deg, #667eea11, #764ba211, #f093fb11)',
                                backgroundSize: '400% 400%',
                            } : {}}
                        >
                            {/* Dot grid */}
                            <div
                                className={`absolute inset-0 pointer-events-none ${previewBg === 'dark' ? 'opacity-[0.04]' : 'opacity-[0.06]'}`}
                                style={{
                                    backgroundImage: 'radial-gradient(circle, #94a3b8 1px, transparent 1px)',
                                    backgroundSize: '20px 20px',
                                }}
                            />

                            {/* Centered preview — widget bubble + chat when open */}
                            <div className="relative z-10 flex flex-col items-center gap-6">
                                <div className={`text-center ${previewBg === 'dark' ? 'text-muted' : 'text-muted'}`}>
                                    <p className="text-[11px] uppercase tracking-widest font-semibold mb-1">Live Preview</p>
                                    <p className="text-[10.5px] opacity-70">Click the widget to open the chat screen</p>
                                </div>

                                {!showChat ? (
                                    <div className={`flex items-center justify-center w-56 h-56 rounded-xl border transition-colors duration-500 ${previewBg === 'dark' ? 'bg-stone-800/40 border-stone-700/50' :
                                        previewBg === 'mesh' ? 'bg-surface/30 border-white/40 backdrop-blur-sm' :
                                            'bg-surface/80 border-ghost/60'
                                        }`}>
                                        <div onClick={() => setShowChat(true)}>
                                            <Widget s={size} interactive />
                                        </div>
                                    </div>
                                ) : (
                                    <div className="relative">
                                        <ChatWidget
                                            agentName="AI Support"
                                            greeting={`Hi there 👋\n\nYou are now speaking with AI Support. How can I help?`}
                                            position="inline"
                                        />
                                        <button
                                            onClick={() => setShowChat(false)}
                                            className="absolute -top-3 -right-3 z-50 w-7 h-7 bg-surface border border-ghost rounded-full flex items-center justify-center shadow-md hover:bg-surface-hover transition-colors"
                                            title="Close chat preview"
                                        >
                                            <X size={14} className="text-muted" />
                                        </button>
                                    </div>
                                )}
                            </div>

                            {/* Bottom-right floating bubble */}
                            <div className="absolute bottom-6 right-6 z-50" onClick={() => setShowChat(!showChat)}>
                                <Widget s={size} interactive />
                            </div>
                        </div>
                    ) : (
                        /* ─── Embed Code Area ──────────────────────── */
                        <div className="flex-1 bg-base p-6 overflow-auto">
                            <div className="max-w-2xl mx-auto space-y-6 mt-4">
                                <div>
                                    <h3 className="text-sm font-medium tracking-tight text-foreground mb-1">Embed on your website</h3>
                                    <p className="text-xs text-muted">
                                        Copy this code snippet and paste it before the closing <code className="bg-surface-hover px-1 py-0.5 rounded text-[10px] border border-ghost font-mono">&lt;/body&gt;</code> tag of any webpage.
                                    </p>
                                </div>

                                <div className="relative">
                                    <pre className="bg-zinc-950 text-zinc-300 border border-zinc-800 rounded-xl p-5 text-[11px] leading-relaxed font-mono overflow-x-auto whitespace-pre">
                                        {embedCode}
                                    </pre>
                                    <button
                                        onClick={copyEmbed}
                                        className="absolute top-3 right-3 flex items-center gap-1.5 px-3 py-1.5 bg-surface/10 hover:bg-surface/20 text-base rounded-xl text-[11px] font-medium transition-colors backdrop-blur-sm"
                                    >
                                        {copied ? <Check size={13} /> : <Copy size={13} />}
                                        {copied ? 'Copied!' : 'Copy'}
                                    </button>
                                </div>

                                {/* Instructions */}
                                <div className="bg-surface border border-ghost rounded-xl p-6 space-y-3">
                                    <h4 className="text-sm font-medium tracking-tight text-foreground">Quick Start</h4>
                                    <ol className="text-xs text-muted space-y-2 list-decimal list-inside">
                                        <li>Replace <code className="bg-surface-hover border border-ghost px-1 py-0.5 rounded text-[10px] font-mono">YOUR_AGENT_ID</code> with your agent ID from Settings.</li>
                                        <li>Replace the script <code className="bg-surface-hover border border-ghost px-1 py-0.5 rounded text-[10px] font-mono">src</code> with your deployed widget URL.</li>
                                        <li>Paste the snippet before <code className="bg-surface-hover border border-ghost px-1 py-0.5 rounded text-[10px] font-mono">&lt;/body&gt;</code> on every page.</li>
                                        <li>The widget will appear in the bottom-right corner automatically.</li>
                                    </ol>
                                </div>

                                {/* Works everywhere */}
                                <div className="flex flex-wrap gap-2">
                                    {['Shopify', 'WordPress', 'Webflow', 'Wix', 'Squarespace', 'Custom HTML'].map(p => (
                                        <span key={p} className="px-2.5 py-1 bg-surface border border-ghost rounded-full text-[10px] font-medium text-muted">
                                            ✓ {p}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        </div>
                    )}
                </div>
                </div>
            </div>
        </>
    );
}
