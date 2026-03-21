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
            <TopBar title="Files" subtitle="Upload documents to train your AI." />

            <div className="flex flex-1 p-7 gap-7">
                <div className="flex-1 min-w-0 flex flex-col gap-7">
                    {/* Upload */}
                    <section className="bg-white border border-stone-200 rounded-xl p-6">
                        <h2 className="text-sm font-semibold text-stone-900 mb-4">Add files</h2>

                        <div className="flex items-center gap-2 px-3 py-2 mb-4 bg-orange-50 border border-orange-200 rounded-lg text-xs text-orange-700">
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
                            className={`border-2 border-dashed rounded-xl py-12 flex flex-col items-center gap-2 cursor-pointer transition-all ${dragActive
                                ? 'border-stone-400 bg-stone-50'
                                : 'border-stone-300 bg-stone-50/50 hover:border-stone-400 hover:bg-stone-50'
                                }`}
                            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                            onDragLeave={() => setDragActive(false)}
                            onDrop={(e) => { e.preventDefault(); setDragActive(false); handleUpload(e.dataTransfer.files); }}
                            onClick={() => fileInputRef.current?.click()}
                        >
                            {uploading ? (
                                <Loader2 size={24} className="text-stone-400 animate-spin" />
                            ) : (
                                <div className="w-10 h-10 rounded-full bg-stone-100 flex items-center justify-center mb-1">
                                    <Upload size={18} className="text-stone-400" />
                                </div>
                            )}
                            <p className="text-sm text-stone-700 font-medium">
                                {uploading ? 'Processing...' : 'Drag & drop files here, or click to select'}
                            </p>
                            <p className="text-xs text-stone-400">Supported: pdf, txt</p>
                        </div>

                        {uploadStatus && (
                            <div className={`mt-3 px-3 py-2 rounded-lg text-xs ${uploadStatus.startsWith('✓') ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-red-50 text-red-700 border border-red-200'}`}>
                                {uploadStatus}
                            </div>
                        )}
                    </section>

                    {/* Document List */}
                    <section className="bg-white border border-stone-200 rounded-xl p-6">
                        <div className="flex items-center justify-between mb-4">
                            <h2 className="text-sm font-semibold text-stone-900">Uploaded documents</h2>
                            <div className="flex items-center gap-1.5 px-3 py-1.5 border border-stone-200 rounded-lg bg-stone-50 text-stone-400">
                                <Search size={13} />
                                <input
                                    type="text"
                                    placeholder="Search..."
                                    value={searchQuery}
                                    onChange={(e) => setSearchQuery(e.target.value)}
                                    className="border-none outline-none bg-transparent text-xs w-24 text-stone-700 placeholder:text-stone-400"
                                />
                            </div>
                        </div>

                        {filteredDocs.length === 0 ? (
                            <div className="text-center py-8">
                                <FileText size={24} className="text-stone-300 mx-auto mb-2" />
                                <p className="text-xs text-stone-400">No documents uploaded yet. Upload a PDF or text file above.</p>
                            </div>
                        ) : (
                            <div className="border border-stone-200 rounded-lg overflow-hidden divide-y divide-stone-100">
                                {filteredDocs.map((doc) => (
                                    <div
                                        key={doc.id}
                                        className="flex items-center justify-between px-4 py-3 bg-white hover:bg-stone-50 transition-colors"
                                    >
                                        <div className="flex items-center gap-3 min-w-0 flex-1">
                                            <FileText size={15} className="text-stone-300 shrink-0" />
                                            <div className="min-w-0 flex-1">
                                                <span className="text-[13px] text-stone-800 font-medium truncate block">{doc.title}</span>
                                                <span className="text-[11px] text-stone-400">{doc.chunk_count} chunks • {doc.source_type}</span>
                                            </div>
                                        </div>
                                        <div className="flex items-center gap-2 shrink-0 ml-4">
                                            <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full text-emerald-600 bg-emerald-50 ring-1 ring-emerald-200">
                                                ✓ Trained
                                            </span>
                                            <button
                                                onClick={() => handleDelete(doc.id)}
                                                className="p-1 text-stone-400 rounded-md hover:bg-red-50 hover:text-red-500 transition-colors"
                                            >
                                                <Trash2 size={13} />
                                            </button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </section>
                </div>

                {/* Right Panel */}
                <div className="w-64 shrink-0">
                    <div className="bg-white border border-stone-200 rounded-xl p-5 sticky top-7">
                        <h3 className="text-sm font-semibold text-stone-900 mb-4">Sources</h3>
                        <div className="flex items-center gap-2 text-xs text-stone-700">
                            <FileText size={14} className="text-stone-400" />
                            <span className="font-medium">{documents.length} Documents</span>
                        </div>
                        <hr className="my-4 border-stone-100" />
                        <div className="flex justify-between text-xs text-stone-500 mb-2">
                            <span>Total chunks</span>
                            <span className="font-medium">{documents.reduce((sum, d) => sum + d.chunk_count, 0)}</span>
                        </div>
                    </div>
                </div>
            </div>
        </>
    );
}
