export default function AuthLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <div className="min-h-screen grid lg:grid-cols-2 bg-surface-hover">
            {/* Left side - Dynamic aesthetic view */}
            <div className="hidden lg:flex flex-col justify-between p-12 relative overflow-hidden bg-foreground hover:opacity-90 border-r border-stone-800">
                <div className="absolute inset-0 z-0 opacity-40" style={{
                    background: 'radial-gradient(circle at 15% 50%, rgba(167, 139, 250, 0.25), transparent 50%), radial-gradient(circle at 85% 30%, rgba(52, 211, 153, 0.25), transparent 50%)',
                    filter: 'blur(60px)'
                }} />
                <div className="relative z-10">
                    <div className="flex items-center gap-2.5 mb-16">
                        <div className="w-8 h-8 flex items-center justify-center rounded-[10px] bg-stone-800 border border-stone-700 shadow-sm">
                            <svg width="20" height="20" viewBox="0 0 48 48" fill="none">
                                <defs>
                                    <linearGradient id="authLogoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                                        <stop offset="0%" stopColor="#c4b5fd" /><stop offset="35%" stopColor="#a7f3d0" />
                                        <stop offset="65%" stopColor="#e0e7ff" /><stop offset="100%" stopColor="#bbf7d0" />
                                    </linearGradient>
                                </defs>
                                <path d="M14 8h20a4 4 0 0 1 4 4v20l-10 7a4 4 0 0 1-4.5 0L14 32V12a4 4 0 0 1 4-4z" fill="url(#authLogoGradient)" />
                                <rect x="19" y="22" width="10" height="2.5" rx="1.25" fill="#1c1c1c" />
                            </svg>
                        </div>
                        <span className="font-bold text-lg text-base tracking-tight" style={{ fontFamily: 'Georgia, serif' }}>AI Support Agent</span>
                    </div>

                    <h1 className="text-4xl lg:text-5xl font-extrabold text-base leading-tight tracking-tight mb-6">
                        Resolve tickets<br />
                        <span className="text-muted">before they happen</span>
                    </h1>
                    <p className="text-muted text-lg max-w-md leading-relaxed">
                        The #1 confidence-aware AI support agent. Trust your automation with our patented multi-factor scoring engine and verified source citations.
                    </p>
                </div>

                <div className="relative z-10 flex items-center gap-4 text-sm text-muted font-medium">
                    <div className="flex -space-x-3">
                        <div className="w-10 h-10 rounded-full bg-stone-800 border-2 border-stone-900" />
                        <div className="w-10 h-10 rounded-full bg-stone-700 border-2 border-stone-900" />
                        <div className="w-10 h-10 rounded-full bg-stone-600 border-2 border-stone-900" />
                    </div>
                    <span>Trusted by 500+ customer support teams</span>
                </div>
            </div>

            {/* Right side - Auth Form */}
            <div className="flex flex-col justify-center items-center p-8 sm:p-12 relative">
                <div className="w-full max-w-[440px]">
                    {children}
                </div>
            </div>
        </div>
    );
}
