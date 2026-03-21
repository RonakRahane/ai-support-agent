import { clerkMiddleware, createRouteMatcher } from '@clerk/nextjs/server';

// Define public routes that don't require authentication
const isPublicRoute = createRouteMatcher([
    '/landing(.*)', // Marketing landing (dashboard is at / and is protected)
    '/sign-in(.*)', // Clerk custom sign-in
    '/sign-up(.*)', // Clerk custom sign-up
]);

export default clerkMiddleware(async (auth, request) => {
    // Protect all routes that are not explicitly public
    if (!isPublicRoute(request)) {
        await auth.protect();
    }
});

export const config = {
    matcher: [
        // Skip Next.js internals and all static files, unless found in search params
        '/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)',
        // Always run for API routes
        '/(api|trpc)(.*)',
    ],
};
