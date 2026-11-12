export const APP_URL = (process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3000").replace(/\/+$/, "");

export const SIGN_IN_URL = `${APP_URL}/sign-in`;
export const SIGN_UP_URL = `${APP_URL}/sign-up`;
export const TERMS_URL = `${APP_URL}/terms`;
export const PRIVACY_URL = `${APP_URL}/privacy`;
export const REFUND_URL = `${APP_URL}/refund`;
