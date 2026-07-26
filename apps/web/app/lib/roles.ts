export const ROLES = ['user', 'admin', 'super_admin'] as const;
export type Role = (typeof ROLES)[number];

const LEGACY: Record<string, Role> = { owner: 'admin', platform_admin: 'super_admin' };

const RANK: Record<Role, number> = { user: 0, admin: 1, super_admin: 2 };

// Unknown values become the weakest role; matching is exact, never case-insensitive.
export function normaliseRole(value: string | null | undefined): Role {
    if (!value) return 'user';
    const candidate = LEGACY[value] ?? value;
    return (candidate in RANK ? candidate : 'user') as Role;
}

// Always compare with atLeast: === on a middle role hides it from the roles above.
export function atLeast(role: string | null | undefined, required: Role): boolean {
    return RANK[normaliseRole(role)] >= RANK[required];
}

const LABEL: Record<Role, string> = {
    user: 'Member',
    admin: 'Workspace owner',
    super_admin: 'Platform admin',
};

export function roleLabel(role: string | null | undefined): string {
    return LABEL[normaliseRole(role)];
}
