export * from './api/http';
export * from './api/account';
export * from './api/admin';
export * from './api/agents';
export * from './api/analytics';
export * from './api/billing';
export * from './api/conversations';
export * from './api/documents';
export * from './api/gaps';
export * from './api/improvement';
export * from './api/inbox';
export * from './api/inboxTicket';
export * from './api/learning';
export * from './api/memory';
export * from './api/notes';
export * from './api/platform';
export * from './api/qa';
export * from './api/replay';
export * from './api/shopify';
export * from './api/suggestions';
export * from './api/traces';
export * from './api/widget';

import type { TokenGetter } from './api/http';
import { createAccountApi } from './api/account';
import { createAdminApi } from './api/admin';
import { createAgentsApi } from './api/agents';
import { createAnalyticsApi } from './api/analytics';
import { createBillingApi } from './api/billing';
import { createConversationsApi } from './api/conversations';
import { createDocumentsApi } from './api/documents';
import { createGapsApi } from './api/gaps';
import { createImprovementApi } from './api/improvement';
import { createInboxActionsApi, createInboxApi } from './api/inbox';
import { createMemoryApi, createMemoryBundleApi } from './api/memory';
import { createNotesApi } from './api/notes';
import { createPlatformApi } from './api/platform';
import { createQAApi, createQAReviewApi } from './api/qa';
import { createReplayApi } from './api/replay';
import { createShopifyApi } from './api/shopify';
import { createSuggestionsApi } from './api/suggestions';
import { createTracesApi } from './api/traces';
import { createWidgetApi } from './api/widget';

// Memoise in components: a new client every render re-runs dependent effects.
export function createApiClient(getToken: TokenGetter) {
    return {
        ...createAccountApi(getToken),
        ...createAdminApi(getToken),
        ...createAgentsApi(getToken),
        ...createAnalyticsApi(getToken),
        ...createBillingApi(getToken),
        ...createConversationsApi(getToken),
        ...createDocumentsApi(getToken),
        ...createGapsApi(getToken),
        ...createImprovementApi(getToken),
        ...createInboxApi(getToken),
        ...createInboxActionsApi(getToken),
        ...createMemoryApi(getToken),
        ...createMemoryBundleApi(getToken),
        ...createNotesApi(getToken),
        ...createPlatformApi(getToken),
        ...createQAApi(getToken),
        ...createQAReviewApi(getToken),
        ...createReplayApi(getToken),
        ...createShopifyApi(getToken),
        ...createSuggestionsApi(getToken),
        ...createTracesApi(getToken),
        ...createWidgetApi(getToken),
    };
}

export type ApiClient = ReturnType<typeof createApiClient>;
