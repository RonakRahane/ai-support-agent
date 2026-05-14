// Clashing classes are both kept, so stylesheet order decides.

export function cn(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}
