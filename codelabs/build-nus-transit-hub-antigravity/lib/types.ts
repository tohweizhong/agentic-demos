export interface NextBusStop {
  caption: string;
  name: string;
  LongName: string;
  ShortName: string;
  latitude: number;
  longitude: number;
}

export interface BusStopsResponse {
  BusStopsResult?: {
    busstops: NextBusStop[];
  };
}

export interface NextBusEta {
  plate: string;
  px: string;
  ts: string;
  jobid: number;
  eta: number;
  eta_s: number;
}

export interface NextBusShuttle {
  name: string;
  caption?: string;
  arrivalTime: string;
  nextArrivalTime: string;
  arrivalTime_veh_plate: string;
  nextArrivalTime_veh_plate: string;
  passengers: string;
  nextPassengers: string;
  routeid: number;
  busstopcode: string;
  _etas: NextBusEta[];
}

export interface ShuttleServiceResponse {
  ShuttleServiceResult?: {
    TimeStamp: string;
    name: string;
    caption: string;
    shuttles: NextBusShuttle[];
  };
}

export interface AnnouncementItem {
  ID: string;
  Text: string;
  Status: string;
  Priority: string;
  Affected_Service_Ids: string;
  Created_On: string;
  Created_By: string;
}

export interface AnnouncementsResponse {
  AnnouncementsResult?: {
    TimeStamp: string;
    Announcement?: AnnouncementItem[];
  };
}

export interface TimetableLesson {
  classNo: string;
  day: string;
  endTime: string;
  startTime: string;
  lessonType: string;
  venue: string;
  size?: number;
  weeks?: number[] | { start: string; end: string };
}

export interface SemesterData {
  semester: number;
  timetable: TimetableLesson[];
  examDate?: string;
  examDuration?: number;
}

export interface ModuleData {
  moduleCode: string;
  title: string;
  semesterData: SemesterData[];
}

export type UrgencyLevel = "green" | "yellow" | "red";

export interface ProcessedShuttle {
  route: string;
  eta: string;
  etaMinutes: number | null;
  plate: string;
  nextEta: string;
  nextPlate: string;
  urgency: UrgencyLevel;
  isOperating: boolean;
}

export interface VenueStopMapping {
  venue: string;
  stopCode: string;
  stopName: string;
  isFallback: boolean;
}

export interface SmartCommuteResult {
  moduleCode: string;
  title: string;
  lesson: TimetableLesson | null;
  venue: string;
  nearestStop: {
    code: string;
    name: string;
  };
  shuttles: ProcessedShuttle[];
}

export interface PopularStop {
  code: string;
  name: string;
  description: string;
}

export interface TransitDashboardData {
  stop: string;
  stopName: string;
  shuttles: ProcessedShuttle[];
  announcements: AnnouncementItem[];
  popularStops: PopularStop[];
  smartCommute?: SmartCommuteResult | null;
  timestamp: string;
}

