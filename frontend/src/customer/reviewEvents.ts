// Shared by both rating entry points and the sidebar; contains no account data.
export const reviewsChanged = () => window.dispatchEvent(new Event('customer-reviews-changed'));
