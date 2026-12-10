import { NextRequest, NextResponse } from "next/server";
import { getShuttleService, getAnnouncements } from "../../../lib/nextbus";
import { POPULAR_STOPS, getSmartCommuteForModule } from "../../../lib/nusmods";
import { TransitDashboardData, SmartCommuteResult } from "../../../lib/types";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const searchParams = req.nextUrl.searchParams;
  const stop = (searchParams.get("stop") || "UTOWN").trim().toUpperCase();
  const moduleParam = searchParams.get("module")?.trim().toUpperCase();

  try {
    const [shuttleData, announcements] = await Promise.all([
      getShuttleService(stop),
      getAnnouncements(),
    ]);

    let smartCommute: SmartCommuteResult | null = null;
    if (moduleParam) {
      smartCommute = await getSmartCommuteForModule(moduleParam);
    }

    const responseData: TransitDashboardData = {
      stop,
      stopName: shuttleData.caption,
      shuttles: shuttleData.shuttles,
      announcements,
      popularStops: POPULAR_STOPS,
      smartCommute,
      timestamp: new Date().toISOString(),
    };

    return NextResponse.json(responseData);
  } catch (err) {
    console.error("Error in /api/transit:", err);
    return NextResponse.json(
      { error: "Failed to load campus transit data" },
      { status: 500 }
    );
  }
}

