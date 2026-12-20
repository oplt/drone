export const CONTROLLED_FLIGHT_DEFAULT_CENTER = { lat: 50.8503, lng: 4.3517 };

export function getControlledFlightApiBase(): string {
  const raw = import.meta.env.VITE_API_BASE_URL ?? "";
  return (raw || "http://localhost:8000").replace(/\/$/, "");
}

