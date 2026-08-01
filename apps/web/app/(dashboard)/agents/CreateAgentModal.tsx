'use client';

import { useEffect, useState } from 'react';
import { Sparkles, X } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Dialog } from '@repo/ui/dialog';
import { Input, Select, Textarea } from '@repo/ui/field';
import { errorMessage, type AvailableModel } from '../../lib/api';
import { modelCostNote, modelOptionLabel } from '../../features/agents/models';
import { useAuth } from '@clerk/nextjs';
import { useApi } from '../../lib/useApi';

function useAvailableModels(open: boolean, onDefault: (modelId: string) => void) {
    const { getToken } = useAuth();
    const api = useApi();
    const [models, setModels] = useState<AvailableModel[]>([]);
    const [loading, setLoading] = useState(false);
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        if (!open) return;
        let active = true;
        setLoading(true);
        setFailed(false);
        api.listAvailableModels()
            .then((list) => {
                if (!active) return;
                setModels(list);
                const fallback = list.find((m) => m.is_default);
                onDefault(fallback?.model_id || list[0]?.model_id || '');
            })
            .catch(() => {
                if (!active) return;
                setModels([]);
                setFailed(true);
            })
            .finally(() => {
                if (active) setLoading(false);
            });
        return () => { active = false; };
        // onDefault changes every render; listing it would refetch the models on every keystroke.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [open, getToken]);

    return { models, loading, failed };
}

export function CreateAgentModal({
    open,
    onClose,
    onCreate,
}: {
    open: boolean;
    onClose: () => void;
    onCreate: (fields: { name: string; description: string; model: string }) => Promise<void>;
}) {
    const [name, setName] = useState('');
    const [description, setDescription] = useState('');
    const [model, setModel] = useState('');
    const [creating, setCreating] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const submit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!name.trim()) return;

        setError(null);
        setCreating(true);
        try {
            await onCreate({ name: name.trim(), description: description.trim(), model });
            setName('');
            setDescription('');
            setModel('');
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setCreating(false);
        }
    };

    return (
        <Dialog open={open} onClose={onClose} title="Create agent" bare>
            <ModalHeader onClose={onClose} />

                <form onSubmit={submit} className="p-5 space-y-4">
                    <AgentFields
                        name={name}
                        description={description}
                        onName={setName}
                        onDescription={setDescription}
                    />

                    <ModelSelect open={open} value={model} onChange={setModel} />

                    <div className="pt-4 flex items-center justify-end gap-2.5 border-t border-ghost">
                        <Button variant="ghost" onClick={onClose}>Cancel</Button>
                        <Button type="submit" variant="primary" loading={creating}>
                            {creating ? 'Creating…' : 'Create Agent'}
                        </Button>
                    </div>
                    {error && (
                        <p className="text-[12px] text-danger border-t border-ghost pt-3">{error}</p>
                    )}
                </form>
        </Dialog>
    );
}

function ModalHeader({ onClose }: { onClose: () => void }) {
    return (
        <div className="flex items-center justify-between px-5 py-4 border-b border-ghost">
            <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-info/10 border border-info/20 text-info flex items-center justify-center">
                    <Sparkles size={15} />
                </div>
                <h2 className="text-sm font-semibold text-foreground">Create New AI Agent</h2>
            </div>
            <button
                onClick={onClose}
                className="text-muted hover:text-foreground p-1.5 rounded-lg hover:bg-surface-hover transition-colors"
            >
                <X size={16} />
            </button>
        </div>
    );
}

// An empty value is valid: the server picks its default model instead of the form guessing one.
function ModelSelect({ open, value, onChange }: { open: boolean; value: string; onChange: (modelId: string) => void }) {
    const { models, loading, failed } = useAvailableModels(open, onChange);

    const options = loading
        ? [{ value: '', label: 'Loading models…', disabled: true }]
        : failed
            ? [{ value: '', label: 'Could not load the models — the default will be used', disabled: true }]
            : models.length === 0
            ? [{ value: '', label: 'No models available', disabled: true }]
            : models.map((m) => ({ value: m.model_id, label: modelOptionLabel(m) }));
    const chosen = models.find((m) => m.model_id === value) ?? models.find((m) => m.is_default);

    return (
        <Select
            label="Model"
            hint={loading || failed ? undefined : modelCostNote(chosen)}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            options={options}
        />
    );
}

function AgentFields({
    name,
    description,
    onName,
    onDescription,
}: {
    name: string;
    description: string;
    onName: (value: string) => void;
    onDescription: (value: string) => void;
}) {
    return (
        <>
            <Input
                label="Agent name"
                required
                placeholder="e.g. Acme Customer Support Bot"
                value={name}
                onChange={(e) => onName(e.target.value)}
            />
            <Textarea
                label="Description and scope"
                rows={2}
                placeholder="Brief description of what this support agent handles…"
                value={description}
                onChange={(e) => onDescription(e.target.value)}
            />
        </>
    );
}
