"use client";

import { useEffect, useState, useCallback, useMemo } from "react";
import {
  Bus,
  Clock,
  AlertTriangle,
  Search,
  MapPin,
  RotateCw,
  GraduationCap,
  Sparkles,
  ArrowRight,
  Send,
  Zap,
  Activity,
  Radio,
  ChevronRight,
  Calendar,
  Layers,
} from "lucide-react";
import {
  TransitDashboardData,
  ProcessedShuttle,
  SmartCommuteResult,
} from "../lib/types";

const POPULAR_STOPS = [
  { code: "UTOWN", name: "UTown", tag: "Residential & Hub", zone: "Zone A" },
  { code: "COM3", name: "COM 3", tag: "School of Computing", zone: "Zone B" },
  { code: "KR-MRT", name: "Kent Ridge MRT", tag: "Circle Line Transit", zone: "Zone C" },
  { code: "CLB", name: "Central Library", tag: "Library & FASS", zone: "Zone A" },
  { code: "LT27", name: "LT 27", tag: "Science / Medicine", zone: "Zone C" },
  { code: "BIZ2", name: "BIZ 2", tag: "NUS Business School", zone: "Zone B" },
];

const SUGGESTED_MODULES = ["CS2030S", "CS1101S", "MA1521", "CS2103T", "IS1108"];

export default function TransitDashboard() {
  const [selectedStop, setSelectedStop] = useState<string>("UTOWN");
  const [data, setData] = useState<TransitDashboardData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshCountdown, setRefreshCountdown] = useState<number>(20);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);

  // Smart Commute Search State
  const [moduleInput, setModuleInput] = useState<string>("");
  const [searchingModule, setSearchingModule] = useState<boolean>(false);
  const [commuteResult, setCommuteResult] = useState<SmartCommuteResult | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);

  // Fetch transit dashboard data
  const fetchData = useCallback(
    async (stopCode: string, showIndicator = false) => {
      if (showIndicator) setIsRefreshing(true);
      try {
        const res = await fetch(`/api/transit?stop=${encodeURIComponent(stopCode)}`);
        if (!res.ok) throw new Error("Failed to fetch data");
        const json: TransitDashboardData = await res.json();
        setData(json);
      } catch (err) {
        console.error("Dashboard fetch error:", err);
      } finally {
        setLoading(false);
        if (showIndicator) setIsRefreshing(false);
        setRefreshCountdown(20);
      }
    },
    []
  );

  // Countdown timer for 20s auto-refresh
  useEffect(() => {
    fetchData(selectedStop);

    const interval = setInterval(() => {
      setRefreshCountdown((prev) => {
        if (prev <= 1) {
          fetchData(selectedStop, true);
          return 20;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [selectedStop, fetchData]);

  // Handle module commute search
  const handleModuleSearch = async (e?: React.FormEvent, customQuery?: string) => {
    if (e) e.preventDefault();
    const query = (customQuery || moduleInput).trim().toUpperCase();
    if (!query) return;

    if (customQuery) {
      setModuleInput(customQuery);
    }

    setSearchingModule(true);
    setSearchError(null);

    try {
      const res = await fetch(
        `/api/transit?stop=${encodeURIComponent(selectedStop)}&module=${encodeURIComponent(
          query
        )}`
      );
      if (!res.ok) throw new Error("Search failed");
      const json: TransitDashboardData = await res.json();
      if (json.smartCommute) {
        setCommuteResult(json.smartCommute);
      } else {
        setSearchError(`No timetable found for module ${query} in AY25/26.`);
        setCommuteResult(null);
      }
    } catch {
      setSearchError("Failed to lookup module timetable. Please verify the code.");
      setCommuteResult(null);
    } finally {
      setSearchingModule(false);
    }
  };

  // Find next arriving bus for the Hero Spotlight
  const nextHeroShuttle = useMemo(() => {
    if (!data?.shuttles) return null;
    const operating = data.shuttles.filter(
      (s) => s.isOperating && s.etaMinutes !== null
    );
    if (operating.length === 0) return null;
    return [...operating].sort((a, b) => (a.etaMinutes ?? 999) - (b.etaMinutes ?? 999))[0];
  }, [data]);

  const hasOperatingBuses = data?.shuttles.some((s) => s.isOperating);

  // SVG Progress Ring calculations (radius 14, circumference 87.96)
  const ringRadius = 14;
  const ringCircumference = 2 * Math.PI * ringRadius;
  const ringProgress = (refreshCountdown / 20) * ringCircumference;

  return (
    <div className="min-h-screen bg-[#070a11] text-slate-100 flex flex-col font-sans selection:bg-[#ff5500] selection:text-white relative overflow-x-hidden">
      {/* Background Cyber Grid Accent */}
      <div className="absolute inset-0 bg-[linear-gradient(to_right,#1f293710_1px,transparent_1px),linear-gradient(to_bottom,#1f293710_1px,transparent_1px)] bg-[size:32px_32px] pointer-events-none" />
      <div className="absolute top-0 right-1/4 w-96 h-96 bg-[#ff5500]/5 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute top-96 left-1/4 w-96 h-96 bg-blue-600/5 rounded-full blur-[120px] pointer-events-none" />

      {/* Airport HUD Header */}
      <header className="border-b border-slate-800/80 bg-[#090e1a]/85 backdrop-blur-xl sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-18 flex items-center justify-between">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-[#ff5500] to-[#ff8800] p-0.5 shadow-[0_0_20px_rgba(255,85,0,0.35)] flex items-center justify-center">
              <div className="w-full h-full bg-[#090e1a]/40 rounded-[10px] flex items-center justify-center backdrop-blur-sm">
                <Bus className="w-6 h-6 text-white" />
              </div>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-extrabold text-lg sm:text-xl text-white tracking-tight flex items-center gap-2">
                  <span>NUS NEXTBUS HUD</span>
                  <span className="text-[#ff5500] text-xs font-mono font-bold px-1.5 py-0.5 rounded bg-[#ff5500]/10 border border-[#ff5500]/30">
                    TRANSIT OPS
                  </span>
                </h1>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                  ONLINE
                </span>
              </div>
              <p className="text-xs text-slate-400 hidden sm:flex items-center gap-2 font-mono">
                <span>TELEMETRY FEED</span>
                <span>&bull;</span>
                <span>AUTHENTICATED NEXTBUS API</span>
                <span>&bull;</span>
                <span>AY25/26 NUSMODS</span>
              </p>
            </div>
          </div>

          {/* Micro-Interaction: Radial SVG Countdown & Refresh Button */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-slate-800 shadow-inner">
              <div className="relative w-8 h-8 flex items-center justify-center">
                <svg className="w-8 h-8 -rotate-90">
                  <circle
                    cx="16"
                    cy="16"
                    r={ringRadius}
                    className="stroke-slate-800"
                    strokeWidth="2.5"
                    fill="transparent"
                  />
                  <circle
                    cx="16"
                    cy="16"
                    r={ringRadius}
                    className="stroke-[#ff5500] transition-all duration-1000 ease-linear"
                    strokeWidth="2.5"
                    strokeDasharray={ringCircumference}
                    strokeDashoffset={ringCircumference - ringProgress}
                    strokeLinecap="round"
                    fill="transparent"
                  />
                </svg>
                <span className="absolute text-[10px] font-mono font-bold text-slate-200">
                  {refreshCountdown}
                </span>
              </div>
              <div className="hidden sm:block text-left">
                <div className="text-[10px] uppercase tracking-wider text-slate-500 font-mono">
                  AUTO-SYNC
                </div>
                <div className="text-xs font-mono font-semibold text-[#ff5500]">
                  {refreshCountdown}s cycle
                </div>
              </div>
            </div>

            <button
              onClick={() => fetchData(selectedStop, true)}
              disabled={isRefreshing}
              className="p-2.5 rounded-xl bg-gradient-to-r from-slate-900 to-slate-800 hover:from-slate-800 hover:to-slate-700 text-slate-200 hover:text-white border border-slate-700/80 active:scale-95 transition-all shadow-md disabled:opacity-50"
              title="Force Refresh Data"
            >
              <RotateCw className={`w-4 h-4 ${isRefreshing ? "animate-spin text-[#ff5500]" : ""}`} />
            </button>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 flex-1 w-full relative z-10">
        {/* Airport Ticker-Tape Alert Banner */}
        {data?.announcements && data.announcements.length > 0 && (
          <div className="rounded-2xl border border-rose-500/40 bg-gradient-to-r from-rose-950/60 via-slate-900/90 to-rose-950/40 p-4 shadow-[0_0_30px_rgba(244,63,94,0.15)] backdrop-blur-md">
            <div className="flex items-center gap-2 mb-2">
              <span className="flex h-2.5 w-2.5 relative">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-rose-500" />
              </span>
              <span className="text-xs font-mono font-bold uppercase tracking-widest text-rose-400">
                CAMPUS TRANSIT ADVISORY BROADCAST
              </span>
            </div>
            <div className="space-y-2">
              {data.announcements.map((a) => (
                <div key={a.ID} className="flex items-start gap-3 text-sm text-rose-200">
                  <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <div className="flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-xs font-bold text-rose-300">
                        NOTICE #{a.ID}
                      </span>
                      {a.Affected_Service_Ids && (
                        <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30">
                          AFFECTED: {a.Affected_Service_Ids}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-slate-300 text-xs sm:text-sm leading-relaxed font-sans">
                      {a.Text}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Sticky Stop Selector Dock */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-slate-400">
              <Radio className="w-4 h-4 text-[#ff5500]" />
              <span>TERMINAL GATE SELECTOR</span>
            </div>
            <div className="text-xs font-mono text-slate-400">
              CURRENT TERMINAL:{" "}
              <span className="text-[#ff5500] font-bold">
                {data?.stopName || selectedStop} ({selectedStop})
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
            {POPULAR_STOPS.map((stop) => {
              const isSelected = selectedStop === stop.code;
              return (
                <button
                  key={stop.code}
                  onClick={() => setSelectedStop(stop.code)}
                  className={`group p-3 rounded-2xl border text-left transition-all duration-200 relative overflow-hidden backdrop-blur-md ${
                    isSelected
                      ? "bg-gradient-to-b from-[#ff5500]/20 to-slate-900 border-[#ff5500] shadow-[0_0_20px_rgba(255,85,0,0.25)] scale-[1.02]"
                      : "bg-slate-900/60 border-slate-800/80 hover:border-slate-700 hover:bg-slate-800/60 text-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${
                        isSelected
                          ? "bg-[#ff5500] text-black font-extrabold"
                          : "bg-slate-800 text-slate-400 font-medium"
                      }`}
                    >
                      {stop.zone}
                    </span>
                    {isSelected && (
                      <span className="w-1.5 h-1.5 rounded-full bg-[#ff5500] animate-ping" />
                    )}
                  </div>

                  <div className="mt-2">
                    <div
                      className={`font-bold text-sm tracking-tight ${
                        isSelected ? "text-white" : "text-slate-200 group-hover:text-white"
                      }`}
                    >
                      {stop.name}
                    </div>
                    <div className="text-[11px] font-mono text-slate-400 truncate mt-0.5">
                      {stop.tag}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* Featured "Next Arriving" Hero Banner (if bus active) */}
        {nextHeroShuttle && nextHeroShuttle.isOperating && (
          <section className="rounded-2xl border border-emerald-500/40 bg-gradient-to-r from-emerald-950/40 via-slate-900/80 to-slate-900/90 p-5 sm:p-6 shadow-[0_0_35px_rgba(16,185,129,0.2)] backdrop-blur-xl relative overflow-hidden">
            <div className="absolute right-0 top-0 w-64 h-64 bg-emerald-500/5 rounded-full blur-3xl pointer-events-none" />

            <div className="flex flex-col md:flex-row md:items-center justify-between gap-5 relative z-10">
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 uppercase tracking-wider flex items-center gap-1.5">
                    <Zap className="w-3 h-3 text-emerald-400 fill-emerald-400" />
                    IMMINENT DEPARTURE AT {selectedStop}
                  </span>
                </div>
                <div className="flex items-baseline gap-3">
                  <div className="text-3xl sm:text-4xl font-extrabold text-white font-mono tracking-tight flex items-center gap-3">
                    <span className="w-12 h-10 rounded-xl bg-emerald-500 text-black font-mono font-extrabold flex items-center justify-center text-xl shadow-lg">
                      {nextHeroShuttle.route}
                    </span>
                    <span>{nextHeroShuttle.eta}</span>
                  </div>
                </div>
                <p className="text-xs text-slate-400 font-mono">
                  {nextHeroShuttle.plate
                    ? `Registered Plate: ${nextHeroShuttle.plate}`
                    : "Live GPS Vehicle Tracking Enabled"}
                  {nextHeroShuttle.nextEta !== "-" && (
                    <span className="ml-2 text-slate-300">
                      &bull; Following bus ETA:{" "}
                      <strong className="text-slate-100">{nextHeroShuttle.nextEta}</strong>
                    </span>
                  )}
                </p>
              </div>

              <div className="flex items-center gap-3 self-start md:self-auto">
                <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800 text-center min-w-[120px]">
                  <div className="text-[10px] font-mono uppercase text-slate-500">GATE STATUS</div>
                  <div className="text-sm font-mono font-bold text-emerald-400 mt-0.5">BOARDING SOON</div>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Airport Departure Board Grid */}
        <section className="space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
            <div className="flex items-center gap-2.5">
              <Activity className="w-5 h-5 text-[#ff5500]" />
              <h2 className="text-base sm:text-lg font-bold text-white tracking-tight font-mono">
                DEPARTURE TIMETABLE &bull; {data?.stopName || selectedStop}
              </h2>
            </div>
            <span className="text-xs font-mono text-slate-400 bg-slate-900 px-2.5 py-1 rounded-lg border border-slate-800">
              TERMINAL REF: {selectedStop}
            </span>
          </div>

          {loading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <div
                  key={i}
                  className="h-40 rounded-2xl bg-slate-900/40 border border-slate-800 animate-pulse"
                />
              ))}
            </div>
          ) : data?.shuttles && data.shuttles.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {data.shuttles.map((shuttle) => (
                <AirportDepartureCard key={shuttle.route} shuttle={shuttle} />
              ))}
            </div>
          ) : (
            <div className="p-10 rounded-2xl bg-slate-900/40 border border-slate-800 text-center space-y-2">
              <p className="text-slate-300 font-mono text-sm">
                No active routes registered for this stop code.
              </p>
            </div>
          )}

          {!hasOperatingBuses && !loading && (
            <div className="p-6 rounded-2xl border border-slate-800 bg-[#090d16] text-center space-y-2 backdrop-blur-md">
              <div className="w-10 h-10 rounded-full bg-slate-800/80 mx-auto flex items-center justify-center text-slate-400">
                <Clock className="w-5 h-5" />
              </div>
              <h3 className="text-sm font-mono font-bold text-slate-300 uppercase">
                Night Off-Service Operations Window
              </h3>
              <p className="text-xs text-slate-400 max-w-lg mx-auto">
                NUS internal shuttle buses conclude operations around 23:00 daily. Regular campus shuttle schedule resumes at 07:00 AM on weekdays and Saturdays.
              </p>
            </div>
          )}
        </section>

        {/* Smart Commute Cockpit (NUSMods Integration) */}
        <section className="bg-[#090e1a]/90 border border-slate-800 rounded-2xl p-5 sm:p-6 shadow-2xl backdrop-blur-xl relative overflow-hidden">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-[#ff5500]">
              <Sparkles className="w-4 h-4" />
              <h2 className="text-xs font-mono font-bold uppercase tracking-widest text-[#ff5500]">
                SMART CLASS COMMUTE RADAR
              </h2>
            </div>
            <span className="text-[11px] font-mono text-slate-400">
              NUSMODS AY25/26 SYNC
            </span>
          </div>

          <form onSubmit={(e) => handleModuleSearch(e)} className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Enter module code (e.g. CS2030S, CS1101S, MA1521)..."
                value={moduleInput}
                onChange={(e) => setModuleInput(e.target.value)}
                className="w-full pl-10 pr-4 py-3 rounded-xl bg-slate-950 border border-slate-800 text-slate-100 placeholder:text-slate-600 text-sm focus:outline-none focus:border-[#ff5500] focus:ring-1 focus:ring-[#ff5500] font-mono uppercase tracking-wider transition-colors"
              />
            </div>
            <button
              type="submit"
              disabled={searchingModule || !moduleInput.trim()}
              className="px-6 py-3 rounded-xl bg-gradient-to-r from-[#ff5500] to-[#ff8800] hover:from-[#ff6611] hover:to-[#ffa022] text-white font-mono font-bold text-xs uppercase tracking-wider flex items-center justify-center gap-2 shadow-[0_0_20px_rgba(255,85,0,0.3)] transition-all disabled:opacity-50 disabled:cursor-not-allowed active:scale-95"
            >
              {searchingModule ? (
                <RotateCw className="w-4 h-4 animate-spin" />
              ) : (
                <GraduationCap className="w-4 h-4" />
              )}
              <span>Calculate Route</span>
            </button>
          </form>

          {/* Quick Module Chips */}
          <div className="flex items-center gap-2 mt-3 flex-wrap">
            <span className="text-[11px] font-mono text-slate-500">QUICK QUERY:</span>
            {SUGGESTED_MODULES.map((mod) => (
              <button
                key={mod}
                onClick={() => handleModuleSearch(undefined, mod)}
                className="px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 hover:border-slate-700 font-mono text-xs transition-colors"
              >
                {mod}
              </button>
            ))}
          </div>

          {searchError && (
            <div className="mt-4 p-3 rounded-xl bg-rose-950/40 border border-rose-500/30 text-rose-300 text-xs font-mono">
              {searchError}
            </div>
          )}

          {/* Commute Result Card */}
          {commuteResult && (
            <div className="mt-5 p-5 rounded-2xl bg-slate-950/90 border border-[#ff5500]/40 space-y-4 shadow-xl">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-extrabold text-[#ff5500] text-base px-2 py-0.5 rounded bg-[#ff5500]/10 border border-[#ff5500]/30">
                      {commuteResult.moduleCode}
                    </span>
                    <span className="text-slate-200 font-bold text-sm">
                      {commuteResult.title}
                    </span>
                  </div>
                  {commuteResult.lesson && (
                    <p className="text-xs font-mono text-slate-400 mt-1 flex items-center gap-2">
                      <Calendar className="w-3.5 h-3.5 text-slate-500" />
                      <span>
                        {commuteResult.lesson.lessonType} ({commuteResult.lesson.classNo}) &bull;{" "}
                        {commuteResult.lesson.day}, {commuteResult.lesson.startTime} -{" "}
                        {commuteResult.lesson.endTime}
                      </span>
                    </p>
                  )}
                </div>

                <button
                  onClick={() => setSelectedStop(commuteResult.nearestStop.code)}
                  className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#ff5500]/15 hover:bg-[#ff5500]/25 text-[#ff5500] border border-[#ff5500]/40 text-xs font-mono font-bold transition-all"
                >
                  <span>SWITCH TO {commuteResult.nearestStop.name} DEPARTURES</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
                <div className="p-3.5 rounded-xl bg-slate-900 border border-slate-800">
                  <div className="text-slate-500 mb-1 flex items-center gap-1.5 uppercase text-[10px]">
                    <MapPin className="w-3.5 h-3.5 text-[#ff5500]" />
                    <span>TIMETABLE VENUE</span>
                  </div>
                  <div className="font-bold text-slate-100 text-sm">
                    {commuteResult.venue}
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-slate-900 border border-slate-800">
                  <div className="text-slate-500 mb-1 flex items-center gap-1.5 uppercase text-[10px]">
                    <Bus className="w-3.5 h-3.5 text-emerald-400" />
                    <span>OPTIMAL BUS STOP</span>
                  </div>
                  <div className="font-bold text-emerald-300 text-sm">
                    {commuteResult.nearestStop.name}{" "}
                    <span className="text-xs text-slate-400">
                      ({commuteResult.nearestStop.code})
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Telegram Companion Banner */}
        <section className="rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-950 via-slate-900 to-[#0c1427] p-6 shadow-xl relative overflow-hidden">
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
            <div className="space-y-2 max-w-2xl">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-blue-500/10 text-blue-400 border border-blue-500/30">
                <Send className="w-3 h-3" />
                TELEGRAM BOT INTERFACE ACTIVE
              </div>
              <h3 className="text-base font-bold text-white font-mono">
                Live Bus Alerts In Your Telegram Chats
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed font-sans">
                Get real-time ETA alerts, vehicle breakdowns, and campus route suggestions with inline keyboard buttons directly in Telegram.
              </p>

              <div className="flex flex-wrap gap-2 pt-1 font-mono text-xs">
                <span className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300">
                  /start
                </span>
                <span className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300">
                  /bus &lt;stop&gt;
                </span>
                <span className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300">
                  /disruptions
                </span>
                <span className="px-2 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300">
                  /class &lt;module&gt;
                </span>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono space-y-1.5 min-w-[240px]">
              <div className="text-slate-500 text-[10px] uppercase">DEVELOPMENT POLLER:</div>
              <div className="text-[#ff5500] font-bold">$ npm run bot:dev</div>
              <div className="text-slate-500 text-[10px] uppercase pt-1">PRODUCTION WEBHOOK:</div>
              <div className="text-emerald-400 font-bold">POST /api/telegram</div>
            </div>
          </div>
        </section>
      </main>

      {/* Cyber Footer */}
      <footer className="border-t border-slate-800/80 py-6 text-center text-xs font-mono text-slate-500 relative z-10">
        <p>
          NUS CAMPUS TRANSIT HUD &bull; POWERED BY NEXTBUS &amp; NUSMODS APIS &bull; BUILT WITH NEXT.JS 16 &amp; GRAMMY
        </p>
      </footer>
    </div>
  );
}

// Airport Departure Card Component
function AirportDepartureCard({ shuttle }: { shuttle: ProcessedShuttle }) {
  const isUrgent = shuttle.isOperating && shuttle.urgency === "green";

  const getStatusDisplay = () => {
    if (!shuttle.isOperating) {
      return {
        badgeBg: "bg-slate-800/60 text-slate-400 border-slate-700/50",
        label: "OFF-SERVICE",
        glow: "",
      };
    }
    switch (shuttle.urgency) {
      case "green":
        return {
          badgeBg: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
          label: "ARRIVING SOON",
          glow: "shadow-[0_0_20px_rgba(16,185,129,0.2)] border-emerald-500/40",
        };
      case "yellow":
        return {
          badgeBg: "bg-amber-500/20 text-amber-300 border-amber-500/40",
          label: "4 - 8 MINS",
          glow: "border-amber-500/30",
        };
      case "red":
      default:
        return {
          badgeBg: "bg-rose-500/20 text-rose-300 border-rose-500/30",
          label: "> 8 MINS",
          glow: "border-slate-800",
        };
    }
  };

  const status = getStatusDisplay();

  return (
    <div
      className={`p-4 sm:p-5 rounded-2xl bg-gradient-to-b from-[#0d1322]/80 to-slate-950 border transition-all duration-200 flex flex-col justify-between backdrop-blur-md relative overflow-hidden group hover:scale-[1.01] ${
        status.glow || "border-slate-800/80"
      }`}
    >
      {isUrgent && (
        <div className="absolute top-0 right-0 w-24 h-24 bg-emerald-500/10 rounded-full blur-2xl pointer-events-none" />
      )}

      <div>
        {/* Header with Route Badge & Urgency Pill */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2.5">
            <span className="w-12 h-9 rounded-xl bg-gradient-to-br from-[#ff5500] to-[#ff7700] text-black font-extrabold font-mono text-base flex items-center justify-center shadow-md">
              {shuttle.route}
            </span>
            <div>
              <div className="text-[10px] font-mono text-slate-500 uppercase">SERVICE</div>
              <div className="text-xs font-mono font-bold text-slate-300">CAMPUS SHUTTLE</div>
            </div>
          </div>

          <span
            className={`text-[10px] font-mono font-bold px-2.5 py-1 rounded-full border ${status.badgeBg}`}
          >
            {status.label}
          </span>
        </div>

        {/* Airport Flip-Board Digital Display */}
        <div className="my-3 p-3 rounded-xl bg-[#060911] border border-slate-800/80 font-mono">
          <div className="text-[10px] uppercase text-slate-500 tracking-wider">NEXT ESTIMATED ARRIVAL</div>
          <div className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white mt-0.5 flex items-baseline justify-between">
            <span>{shuttle.eta}</span>
            {shuttle.plate && (
              <span className="text-xs text-slate-400 font-mono font-normal">
                {shuttle.plate}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Subsequent Bus Telemetry */}
      <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between text-xs font-mono text-slate-400">
        <span className="text-slate-500 text-[11px]">FOLLOWING VEHICLE:</span>
        <span className="text-slate-300 font-medium">
          {shuttle.nextEta !== "-" ? shuttle.nextEta : "NO PREDICTION"}
          {shuttle.nextPlate ? ` (${shuttle.nextPlate})` : ""}
        </span>
      </div>
    </div>
  );
}
