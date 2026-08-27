// The snippet carries no design, so published design changes reach live sites on their next load.

export function embedSnippet(hostUrl: string, apiBase: string, credential: string): string {
    return `<script src="${hostUrl}/widget.js" data-agent-id="${credential}"\n        data-api-base="${apiBase}" async></script>`;
}
