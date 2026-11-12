import { clerkMiddleware, createRouteMatcher } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';

const isPublicRoute = createRouteMatcher([
    '/sign-in(.*)',
    '/sign-up(.*)',
    // Legal pages are linked from sign-up and footer, so they open without an account.
    '/terms',
    '/privacy',
    '/refund',
]);

// A bare agent URL goes to its playground; redirecting here saves two full server renders.
const BARE_AGENT = /^\/agents\/([^/]+)\/?$/;

export default clerkMiddleware(async (auth, request) => {
    if (isPublicRoute(request)) return;

    const bare = BARE_AGENT.exec(request.nextUrl.pathname);
    if (bare && bare[1] !== 'new') {
        const url = request.nextUrl.clone();
        url.pathname = `/agents/${bare[1]}/playground`;
        return NextResponse.redirect(url);
    }

    // Not auth.protect(): Clerk would show signed-out visitors a not-found page.
    const { userId } = await auth();
    if (!userId) {
        const signInUrl = new URL('/sign-in', request.url);
        const returnPath = request.nextUrl.pathname + request.nextUrl.search;
        signInUrl.searchParams.set('redirect_url', returnPath);
        return NextResponse.redirect(signInUrl);
    }
});

export const config = {
    matcher: [
        '/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)',
        '/(api|trpc)(.*)',
    ],
};
