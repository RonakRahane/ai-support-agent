'use client';

import { useState, useEffect, useRef } from 'react';
import { useAuth } from '@clerk/nextjs';
import { Upload, Search, FileText, AlertCircle, Trash2, Loader2 } from 'lucide-react';
import TopBar from '../components/layout/TopBar';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface DocumentSource {
    id: string;
    title: string;
    source_type: string;
    chunk_count: number;
    created_at: string;
}

export default function FilesPage() {
    const { getToken } = useAuth();
    const [documents, setDocuments] = useState<DocumentSource[]>([]);
    const [searchQuery, setSearchQuery] = useState('');
    const [dragActive, setDragActive] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [uploadStatus, setUploadStatus] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    // Fetch documents on mount
    useEffect(() => {
        fetchDocuments();
    }, []);

    const fetchDocuments = async () => {
        try {
            const token = await getToken();
            const res = await fetch(`${API_URL}/api/v1/documents/`, {
                headers: { Authorization: `Bearer ${token}` }
            });
            if (res.ok) {
                const data = await res.json();
                setDocuments(data);
            }
        } catch (err) {
            console.error('Failed to fetch documents:', err);
        }
    };

    const handleUpload = async (files: FileList | null) => {
        if (!files || files.length === 0) return;

        setUploading(true);
        setUploadStatus(null);

        for (const file of Array.from(files)) {
            try {
                const token = await getToken();
                const formData = new FormData();
                formData.append('file', file);

                const res = await fetch(`${API_URL}/api/v1/documents/upload`, {
                    method: 'POST',
                    headers: { Authorization: `Bearer ${token}` },
                    body: formData,
                });

                if (res.ok) {
                    const data = await res.json();
                    setUploadStatus(`✓ ${data.title}: ${data.chunks_created} chunks created`);
                } else {
                    const err = await res.json();
                    setUploadStatus(`✗ ${file.name}: ${err.detail || 'Upload failed'}`);
                }
            } catch (err) {
                setUploadStatus(`✗ ${file.name}: Network error`);
            }
        }

        setUploading(false);
        fetchDocuments();
    };

    const handleDelete = async (docId: string) => {
        try {
            const token = await getToken();
            const res = await fetch(`${API_URL}/api/v1/documents/${docId}`, {
                method: 'DELETE',
                headers: { Authorization: `Bearer ${token}` }
            });
            if (res.ok) {
                fetchDocuments();
            }
        } catch (err) {
            console.error('Failed to delete:', err);
        }
    };

    const filteredDocs = documents.filter((d) =>
        d.title.toLowerCase().includes(searchQuery.toLowerCase())
    );

    return (
        <>
            <TopBar title="" subtitle="" />

            <div className="flex flex-1 px-4 md:px-8 pb-12 pt-6 max-w-[1400px] mx-auto w-full gap-8">
                <div className="flex-1 min-w-0 flex flex-col gap-6">
                    {/* Midday Header */}
                    <div className="mb-2 pt-2">
                        <h1 className="text-2xl md:text-[32px] text-foreground font-serif tracking-tight leading-tight">
                            Files
                        </h1>
                        <p className="text-[13px] text-muted mt-1 font-medium">Upload documents to train your AI.</p>
                    </div>
                    {/* Upload */}
                    <section className="bg-surface border border-ghost rounded-xl p-8">
                        <h2 className="text-sm font-medium tracking-tight text-foreground mb-4">Add files</h2>

                        <div className="flex items-center gap-2 px-3 py-2 mb-4 bg-orange-500/10 border border-orange-500/20 rounded-xl text-xs text-orange-600 dark:text-orange-400">
                            <AlertCircle size={14} className="shrink-0" />
                            <span>If you are uploading a PDF, make sure you can select/highlight the text.</span>
                        </div>

                        <input
                            ref={fileInputRef}
                            type="file"
                            accept=".pdf,.txt"
                            multiple
                            className="hidden"
                            onChange={(e) => handleUpload(e.target.files)}
                        />

                        <div
                            className={`border border-dashed rounded-xl py-16 flex flex-col items-center gap-3 cursor-pointer transition-all duration-300 ${dragActive
                                ? 'border-foreground bg-surface-hover'
                                : 'border-ghost bg-surface hover:border-subtle hover:bg-surface-hover/50'
                                }`}
                            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                            onDragLeave={() => setDragActive(false)}
                            onDrop={(e) => { e.preventDefault(); setDragActive(false); handleUpload(e.dataTransfer.files); }}
                            onClick={() => fileInputRef.current?.click()}
                        >
                            {uploading ? (
                                <Loader2 size={24} className="text-muted animate-spin" />
                            ) : (
                                <div className="w-12 h-12 rounded-full bg-surface-hover flex items-center justify-center mb-1 ring-1 ring-ghost">
                                    <Upload size={18} className="text-muted" />
                                </div>
                            )}
                            <p className="text-sm text-foreground font-medium tracking-tight">
                                {uploading ? 'Processing...' : 'Drag & drop files here, or click to select'}
                            </p>
                            <p className="text-xs text-muted">Supported: pdf, txt</p>
                        </div>

                        {uploadStatus && (
                            <div className={`mt-3 px-3 py-2 rounded-xl text-xs ${uploadStatus.startsWith('✓') ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-red-50 text-red-700 border border-red-200'}`}>
                                {uploadStatus}
                            </div>
                        )}
                    </section>

                    {/* Document List */}
                    <section className="bg-surface border border-ghost rounded-xl p-8">
                        <div className="flex items-center justify-between mb-6">
                            <h2 className="text-sm font-medium tracking-tight text-foreground">Uploaded documents</h2>
                            <div className="flex items-center gap-2 px-3 py-1.5 border border-ghost rounded-xl bg-surface-hover text-muted transition-colors focus-within:border-subtle focus-within:bg-surface">
                                <Search size={14} />
                                <input
                                    type="text"
                                    placeholder="Search..."
                                    value={searchQuery}
                                    onChange={(e) => setSearchQuery(e.target.value)}
                                    className="border-none outline-none bg-transparent text-xs w-32 text-foreground placeholder:text-muted"
                                />
                            </div>
                        </div>

                        {filteredDocs.length === 0 ? (
                            <div className="text-center py-12 border border-dashed border-ghost rounded-xl bg-base">
                                <FileText size={24} className="text-muted/50 mx-auto mb-3" />
                                <p className="text-sm font-medium text-foreground tracking-tight">No documents uploaded</p>
                                <p className="text-xs text-muted mt-1">Upload a PDF or text file above to get started.</p>
                            </div>
                        ) : (
                            <div className="border border-ghost rounded-xl overflow-hidden divide-y divide-ghost">
                                {filteredDocs.map((doc) => (
                                    <div
                                        key={doc.id}
                                        className="flex items-center justify-between px-5 py-3.5 bg-surface hover:bg-surface-hover transition-colors duration-200"
                                    >
                                        <div className="flex items-center gap-4 min-w-0 flex-1">
                                            <div className="w-8 h-8 rounded-xl bg-base flex flex-col items-center justify-center border border-ghost shrink-0">
                                                <FileText size={14} className="text-muted" />
                                            </div>
                                            <div className="min-w-0 flex-1">
                                                <span className="text-[13px] text-foreground font-medium tracking-tight truncate block">{doc.title}</span>
                                                <span className="text-[11px] text-muted">{doc.chunk_count} chunks • {doc.source_type}</span>
                                            </div>
                                        </div>
                                        <div className="flex items-center gap-3 shrink-0 ml-4">
                                            <span className="text-[11px] font-medium px-2.5 py-1 rounded-full text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 ring-1 ring-emerald-500/20">
                                                ✓ Trained
                                            </span>
                                            <button
                                                onClick={() => handleDelete(doc.id)}
                                                className="p-1.5 text-muted rounded-xl hover:bg-red-500/10 hover:text-red-500 transition-colors duration-200"
                                            >
                                                <Trash2 size={14} />
                                            </button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </section>
                </div>

                {/* Right Panel */}
                <div className="w-64 shrink-0 mt-[116px]">
                    <div className="bg-surface border border-ghost rounded-xl p-6 sticky top-24">
                        <h3 className="text-sm font-medium tracking-tight text-foreground mb-4">Sources</h3>
                        <div className="flex items-center gap-2.5 text-xs text-foreground">
                            <div className="w-6 h-6 rounded bg-surface-hover flex items-center justify-center">
                                <FileText size={12} className="text-muted" />
                            </div>
                            <span className="font-medium">{documents.length} Documents</span>
                        </div>
                        <hr className="my-5 border-ghost" />
                        <div className="flex justify-between text-xs text-muted mb-2">
                            <span>Total chunks</span>
                            <span className="font-medium text-foreground">{documents.reduce((sum, d) => sum + d.chunk_count, 0)}</span>
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
