import {
  ModuleData,
  TimetableLesson,
  SmartCommuteResult,
  VenueStopMapping,
  PopularStop,
} from "./types";
import { getShuttleService } from "./nextbus";

const NUSMODS_BASE_URL = "https://api.nusmods.com/v2/2025-2026";

export const POPULAR_STOPS: PopularStop[] = [
  { code: "UTOWN", name: "UTown", description: "University Town" },
  { code: "COM3", name: "COM 3", description: "School of Computing" },
  { code: "KR-MRT", name: "Kent Ridge MRT", description: "Circle Line Transit" },
  { code: "CLB", name: "Central Library", description: "Central Library / FASS" },
  { code: "LT27", name: "LT 27", description: "Science / Medicine" },
  { code: "BIZ2", name: "BIZ 2", description: "NUS Business School" },
];

export function resolveVenueToStop(venueRaw: string): VenueStopMapping {
  const venue = (venueRaw || "").trim().toUpperCase();

  if (!venue) {
    return {
      venue: "Unknown Venue",
      stopCode: "UTOWN",
      stopName: "University Town",
      isFallback: true,
    };
  }

  // School of Computing
  if (
    venue.startsWith("COM1") ||
    venue.startsWith("COM2") ||
    venue.startsWith("COM3") ||
    venue.startsWith("COM4") ||
    venue.includes("COMPUTING")
  ) {
    return {
      venue: venueRaw,
      stopCode: "COM3",
      stopName: "COM 3",
      isFallback: false,
    };
  }

  // Science / Medicine
  if (
    venue.startsWith("LT27") ||
    venue.startsWith("S17") ||
    venue.startsWith("S16") ||
    venue.startsWith("S15") ||
    venue.startsWith("S14") ||
    venue.startsWith("S13") ||
    venue.startsWith("S12") ||
    venue.startsWith("S11") ||
    venue.startsWith("S10") ||
    venue.includes("SCIENCE")
  ) {
    return {
      venue: venueRaw,
      stopCode: "LT27",
      stopName: "LT 27 / Science",
      isFallback: false,
    };
  }

  // University Town
  if (
    venue.startsWith("UT") ||
    venue.startsWith("UTOWN") ||
    venue.startsWith("ERC") ||
    venue.includes("STEPHEN RIADY") ||
    venue.includes("TOWN PLAZA") ||
    venue.includes("TEMBUSU") ||
    venue.includes("CAPT") ||
    venue.includes("RC4")
  ) {
    return {
      venue: venueRaw,
      stopCode: "UTOWN",
      stopName: "University Town",
      isFallback: false,
    };
  }

  // Central Library / FASS
  if (
    venue.startsWith("CLB") ||
    venue.startsWith("LIBRARY") ||
    venue.startsWith("AS") ||
    venue.startsWith("VENTUS") ||
    venue.startsWith("LT13")
  ) {
    return {
      venue: venueRaw,
      stopCode: "CLB",
      stopName: "Central Library / FASS",
      isFallback: false,
    };
  }

  // Business School
  if (
    venue.startsWith("BIZ1") ||
    venue.startsWith("BIZ2") ||
    venue.startsWith("BIZ") ||
    venue.startsWith("HSSML") ||
    venue.startsWith("MOCHTAR")
  ) {
    return {
      venue: venueRaw,
      stopCode: "BIZ2",
      stopName: "BIZ 2",
      isFallback: false,
    };
  }

  // Engineering
  if (
    venue.startsWith("EA") ||
    venue.startsWith("E1") ||
    venue.startsWith("E2") ||
    venue.startsWith("E3") ||
    venue.startsWith("E4") ||
    venue.startsWith("E5") ||
    venue.startsWith("ENG") ||
    venue.includes("TECHNO")
  ) {
    return {
      venue: venueRaw,
      stopCode: "EA",
      stopName: "Engineering",
      isFallback: false,
    };
  }

  // Kent Ridge MRT / NUH
  if (
    venue.startsWith("KR-MRT") ||
    venue.startsWith("NUH") ||
    venue.startsWith("NUHS") ||
    venue.startsWith("MD1") ||
    venue.startsWith("MD6")
  ) {
    return {
      venue: venueRaw,
      stopCode: "KR-MRT",
      stopName: "Kent Ridge MRT",
      isFallback: false,
    };
  }

  // Fallback to UTown
  return {
    venue: venueRaw,
    stopCode: "UTOWN",
    stopName: "University Town",
    isFallback: true,
  };
}

export async function fetchModuleData(moduleCode: string): Promise<ModuleData | null> {
  const cleanCode = moduleCode.trim().toUpperCase();
  if (!cleanCode) return null;

  try {
    const res = await fetch(`${NUSMODS_BASE_URL}/modules/${encodeURIComponent(cleanCode)}.json`, {
      next: { revalidate: 86400 },
    });

    if (!res.ok) {
      return null;
    }

    return (await res.json()) as ModuleData;
  } catch (err) {
    console.error(`Error fetching module data for ${cleanCode}:`, err);
    return null;
  }
}

export async function getSmartCommuteForModule(
  moduleCode: string
): Promise<SmartCommuteResult | null> {
  const moduleData = await fetchModuleData(moduleCode);
  if (!moduleData) return null;

  // Find semester with timetable (prefer Semester 2 then 1)
  const semester =
    moduleData.semesterData.find((s) => s.semester === 2 && s.timetable?.length > 0) ||
    moduleData.semesterData.find((s) => s.semester === 1 && s.timetable?.length > 0) ||
    moduleData.semesterData[0];

  const timetable = semester?.timetable || [];

  // Pick first physical lesson (skip virtual / e-learning if physical venue exists)
  let chosenLesson: TimetableLesson | null = null;
  for (const lesson of timetable) {
    const v = (lesson.venue || "").toUpperCase();
    if (v && !v.includes("E-LEARN") && !v.includes("VIRTUAL") && !v.includes("ONLINE")) {
      chosenLesson = lesson;
      break;
    }
  }

  if (!chosenLesson && timetable.length > 0) {
    chosenLesson = timetable[0];
  }

  const venue = chosenLesson?.venue || "University Town";
  const mapping = resolveVenueToStop(venue);

  // Fetch shuttle timings at the mapped bus stop
  const { shuttles } = await getShuttleService(mapping.stopCode);

  return {
    moduleCode: moduleData.moduleCode,
    title: moduleData.title,
    lesson: chosenLesson,
    venue,
    nearestStop: {
      code: mapping.stopCode,
      name: mapping.stopName,
    },
    shuttles,
  };
}

