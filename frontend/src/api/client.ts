export type ServiceStatus = { status: "healthy"; api_version: string };

export async function fetchSystemStatus(): Promise<ServiceStatus> {
  const response = await fetch("/api/v1/system/status");
  if (!response.ok) {
    throw new Error(`Status request failed with HTTP ${response.status}`);
  }
  return (await response.json()) as ServiceStatus;
}
