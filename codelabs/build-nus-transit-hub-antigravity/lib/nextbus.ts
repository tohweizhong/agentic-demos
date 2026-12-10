import {
  NextBusStop,
  BusStopsResponse,
  ShuttleServiceResponse,
  AnnouncementsResponse,
  AnnouncementItem,
  ProcessedShuttle,
  UrgencyLevel,
} from "./types";

const NEXTBUS_BASE_URL = "https://nnextbus.nus.edu.sg";

function getAuthHeader(): string {
  const username = process.env.NEXTBUS_USERNAME || "NUSnextbus";
  const password = process.env.NEXTBUS_PASSWORD || '13dL?zY,3feWR^"T';
  const credentials = Buffer.from(`${username}:${password}`).toString("base64");
  return `Basic ${credentials}`;
}

export function stripHtml(input: string): string {
  if (!input) return "";
  return input
    .replace(/<[^>]*>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .trim();
}

export function computeUrgency(etaMinutes: number | null, isOperating: boolean): UrgencyLevel {
  if (!isOperating || etaMinutes === null) {
    return "red";
  }
  if (etaMinutes <= 3) {
    return "green";
  }
  if (etaMinutes <= 8) {
    return "yellow";
  }
  return "red";
}

export function parseEtaMinutes(rawArrivalTime: string, fallbackEta?: number): number | null {
  if (!rawArrivalTime || rawArrivalTime === "-") {
    if (typeof fallbackEta === "number" && !isNaN(fallbackEta)) {
      return fallbackEta;
    }
    return null;
  }
  if (rawArrivalTime.toLowerCase() === "arr") {
    return 0;
  }
  const parsed = parseInt(rawArrivalTime, 10);
  if (!isNaN(parsed)) {
    return parsed;
  }
  if (typeof fallbackEta === "number" && !isNaN(fallbackEta)) {
    return fallbackEta;
  }
  return null;
}

export function formatEtaDisplay(etaMinutes: number | null, rawArrivalTime: string): string {
  if (rawArrivalTime && rawArrivalTime.toLowerCase() === "arr") {
    return "Arriving";
  }
  if (etaMinutes === null) {
    return "No Service";
  }
  if (etaMinutes === 0) {
    return "Arriving";
  }
  if (etaMinutes === 1) {
    return "1 min";
  }
  return `${etaMinutes} mins`;
}

export async function getBusStops(): Promise<NextBusStop[]> {
  try {
    const res = await fetch(`${NEXTBUS_BASE_URL}/BusStops`, {
      headers: {
        Authorization: getAuthHeader(),
        Accept: "application/json",
      },
      next: { revalidate: 3600 },
    });

    if (!res.ok) {
      throw new Error(`Failed to fetch bus stops: ${res.statusText}`);
    }

    const data: BusStopsResponse = await res.json();
    return data.BusStopsResult?.busstops || [];
  } catch (error) {
    console.error("Error fetching bus stops:", error);
    return [];
  }
}

export async function getShuttleService(
  busStopName: string
): Promise<{ caption: string; shuttles: ProcessedShuttle[] }> {
  try {
    const res = await fetch(
      `${NEXTBUS_BASE_URL}/ShuttleService?busstopname=${encodeURIComponent(
        busStopName
      )}`,
      {
        headers: {
          Authorization: getAuthHeader(),
          Accept: "application/json",
        },
        cache: "no-store",
      }
    );

    if (!res.ok) {
      throw new Error(`Failed to fetch shuttle service for ${busStopName}: ${res.statusText}`);
    }

    const data: ShuttleServiceResponse = await res.json();
    const result = data.ShuttleServiceResult;
    const caption = result?.caption || busStopName;
    const shuttlesRaw = result?.shuttles || [];

    const shuttles: ProcessedShuttle[] = shuttlesRaw.map((s) => {
      const firstFallbackEta = s._etas && s._etas.length > 0 ? s._etas[0].eta : undefined;
      const secondFallbackEta = s._etas && s._etas.length > 1 ? s._etas[1].eta : undefined;

      const etaMinutes = parseEtaMinutes(s.arrivalTime, firstFallbackEta);
      const nextEtaMinutes = parseEtaMinutes(s.nextArrivalTime, secondFallbackEta);

      const isOperating =
        etaMinutes !== null &&
        (s.arrivalTime !== "-" || (firstFallbackEta !== undefined && firstFallbackEta < 120));

      const urgency = computeUrgency(etaMinutes, isOperating);

      return {
        route: s.name,
        eta: isOperating ? formatEtaDisplay(etaMinutes, s.arrivalTime) : "Off Service",
        etaMinutes: isOperating ? etaMinutes : null,
        plate: s.arrivalTime_veh_plate && s.arrivalTime_veh_plate !== "-" ? s.arrivalTime_veh_plate : "",
        nextEta: isOperating && nextEtaMinutes !== null ? formatEtaDisplay(nextEtaMinutes, s.nextArrivalTime) : "-",
        nextPlate: s.nextArrivalTime_veh_plate && s.nextArrivalTime_veh_plate !== "-" ? s.nextArrivalTime_veh_plate : "",
        urgency,
        isOperating,
      };
    });

    return { caption, shuttles };
  } catch (error) {
    console.error(`Error fetching shuttle service for ${busStopName}:`, error);
    return { caption: busStopName, shuttles: [] };
  }
}

export async function getAnnouncements(): Promise<AnnouncementItem[]> {
  try {
    const res = await fetch(`${NEXTBUS_BASE_URL}/Announcements`, {
      headers: {
        Authorization: getAuthHeader(),
        Accept: "application/json",
      },
      cache: "no-store",
    });

    if (!res.ok) {
      throw new Error(`Failed to fetch announcements: ${res.statusText}`);
    }

    const data: AnnouncementsResponse = await res.json();
    const rawAnnouncements = data.AnnouncementsResult?.Announcement || [];

    return rawAnnouncements
      .filter((a) => a.Status?.toLowerCase() === "enabled")
      .map((a) => ({
        ...a,
        Text: stripHtml(a.Text),
      }));
  } catch (error) {
    console.error("Error fetching announcements:", error);
    return [];
  }
}

