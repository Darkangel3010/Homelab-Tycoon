export type ServiceStatus = { status: "healthy" | "unavailable"; api_version: string };

export async function fetchSystemStatus(): Promise<ServiceStatus> {
  const response = await fetch("/api/v1/system/status");
  if (!response.ok) {
    throw new Error("errors.api_unavailable");
  }
  return (await response.json()) as ServiceStatus;
}

