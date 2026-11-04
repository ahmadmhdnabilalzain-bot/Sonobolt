// STUB: everything about sign-in and payment lives here, so that Apple, Google and Stripe plug in
// without touching a screen. Nothing below talks to a provider, and no account exists yet.

export const providers = [
  { id: "apple", label: "Continue with Apple" },
  { id: "google", label: "Continue with Google" },
];

export const signInEnabled = false;
export const checkoutEnabled = false;

// Later: the signed-in customer as { name, email }, used to fill in the order form.
export function currentUser() {
  return null;
}

export async function signIn(provider) {
  return { ok: false, provider, reason: "not_available" };
}

export async function signOut() {}

// Called once with each new job. Later: open Stripe Checkout for job.invoice.
export async function checkout(job) {
  return { ok: false, job: job.id, reason: "not_available" };
}
