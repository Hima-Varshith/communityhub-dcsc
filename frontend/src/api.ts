export type Category = "ITEM" | "SERVICE" | "ACTIVITY";
export type OfferMode = "SALE" | "SHARE" | "DONATE";

export type User = { id: number; email: string; display_name: string };
export type Session = { access_token: string; user: User };

export type Listing = {
  id: number;
  owner_id: number;
  owner_name: string;
  category: Category;
  offer_mode: OfferMode | null;
  title: string;
  description: string;
  location: string | null;
  capacity: number;
  available_count: number;
  confirmed_count: number;
  price_cents: number | null;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
  image_path: string | null;
};

export type Reservation = {
  id: number;
  listing_id: number;
  listing_title: string;
  status: "PENDING" | "CONFIRMED" | "EXPIRED" | "CANCELLED";
  expires_at: string | null;
  created_at: string;
};

export type WaitlistEntry = {
  id: number;
  listing_id: number;
  listing_title: string;
  status: "WAITING" | "OFFERED" | "FULFILLED" | "CANCELLED";
  reservation_id: number | null;
  position: number | null;
  created_at: string;
};

export type Notification = {
  id: number;
  listing_id: number;
  listing_title: string;
  reservation_id: number | null;
  kind: "RESERVATION_CONFIRMED" | "RESERVATION_CANCELLED" | "WAITLIST_OFFERED";
  message: string;
  reservation_status: Reservation["status"] | null;
  reservation_expires_at: string | null;
  created_at: string;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code?: string,
  ) {
    super(message);
  }
}

export async function request<T>(
  path: string,
  token?: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: options.method ?? "GET",
    headers: {
      ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  return readResponse<T>(response);
}

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new ApiError(
      typeof detail?.message === "string" ? detail.message : "The request could not be completed.",
      response.status,
      typeof detail?.code === "string" ? detail.code : undefined,
    );
  }
  return body as T;
}

export async function uploadListingImage(listingId: number, file: File, token: string): Promise<Listing> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`/api/listings/${listingId}/image`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  return readResponse<Listing>(response);
}
