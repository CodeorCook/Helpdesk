import type { Role } from './api';

// Explicit app routes only: never navigate to an arbitrary URL supplied at login.
const destinations: Record<Role, RegExp> = {
  customer: /^\/customer(?:\/(?:tickets(?:\/(?:new|\d+))?|reviews|profile))?$/,
  staff: /^\/staff(?:\/(?:queue|mine|new|recommended|team|(?:tickets|requests)\/\d+))?$/,
  manager: /^\/manager(?:\/(?:users(?:\/\d+)?|groups(?:\/\d+)?|tickets(?:\/\d+)?|sla|reports|routing))?$/,
};

export function safeReturnTo(value: unknown): string | null {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || /[\\\s\u0000-\u001f\u007f]/.test(value)) return null;
  try {
    const url = new URL(value, 'https://helpdesk.invalid');
    if (url.origin !== 'https://helpdesk.invalid') return null;
    if (url.searchParams.has('token') || url.searchParams.has('reset_token') || /(?:^#|[&#])token=/i.test(url.hash)) return null;
    // Keep old public CTA aliases compatible without restoring a second redirect.
    const path = url.pathname === '/support/new' ? '/customer/tickets/new'
      : url.pathname === '/support/lookup' ? '/customer/tickets' : url.pathname;
    if (!Object.values(destinations).some(pattern => pattern.test(path))) return null;
    return path + url.search + url.hash;
  } catch { return null; }
}

export function authLink(path: '/login' | '/register' | '/forgot-password', returnTo: unknown): string {
  const destination = safeReturnTo(returnTo);
  return destination ? `${path}?${new URLSearchParams({ returnTo: destination })}` : path;
}

export function afterLogin(role: Role, returnTo: unknown): string {
  const destination = safeReturnTo(returnTo);
  return destination && destinations[role].test(new URL(destination, 'https://helpdesk.invalid').pathname)
    ? destination : `/${role}`;
}
