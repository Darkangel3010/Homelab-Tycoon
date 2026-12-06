export type Account = { username: string; role: string };
export type Policy = "public" | "invitation" | "approval" | "closed";
export type World = {
  id: string;
  name: string;
  version: number;
  access: "open" | "restricted";
  enrollment: Policy;
};
export type WorldChoice = World & {
  can_enter: boolean;
  invitation_id: string | null;
  application_status: "pending" | "approved" | "rejected" | null;
};
export type Player = { id: string; world_id: string };

export class PlatformError extends Error {
  constructor(public readonly status: number) {
    super(`HTTP ${status}`);
  }
}

export async function platform<T>(
  path: string,
  method = "GET",
  body?: Record<string, string | number | boolean>,
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "X-Homelab-Request": "1",
      ...(body && { "Content-Type": "application/json" }),
    },
    body: body && JSON.stringify(body),
  });
  if (!response.ok) throw new PlatformError(response.status);
  return ([202, 204].includes(response.status) ? undefined : await response.json()) as T;
}
