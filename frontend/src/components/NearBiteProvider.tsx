"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

interface GeoPoint {
  lat: number;
  lng: number;
}

interface AppState {
  locality: string;
  setLocality: (value: string) => void;
  userCoords: GeoPoint | null;
  setUserCoords: (coords: GeoPoint | null) => void;
  savedIds: string[];
  toggleSaved: (id: string) => void;
  isSaved: (id: string) => boolean;
}

const STORAGE_SAVED_KEY = "nearbite_saved_messes_v1";
const STORAGE_LOCALITY_KEY = "nearbite_locality_v1";

const AppContext = createContext<AppState | null>(null);

export function NearBiteProvider({ children }: { children: React.ReactNode }) {
  const [locality, setLocalityState] = useState("Deccan");
  const [userCoords, setUserCoords] = useState<GeoPoint | null>(null);
  const [savedIds, setSavedIds] = useState<string[]>([]);

  useEffect(() => {
    try {
      const storedSaved = window.localStorage.getItem(STORAGE_SAVED_KEY);
      if (storedSaved) {
        const parsed = JSON.parse(storedSaved) as unknown;
        if (Array.isArray(parsed)) {
          setSavedIds(parsed.filter((v): v is string => typeof v === "string"));
        }
      }
      const storedLocality = window.localStorage.getItem(STORAGE_LOCALITY_KEY);
      if (storedLocality) {
        setLocalityState(storedLocality);
      }
    } catch {
      // Ignore storage errors in restricted browsing modes
    }
  }, []);

  const setLocality = useCallback((value: string) => {
    setLocalityState(value);
    setUserCoords(null);
    try {
      window.localStorage.setItem(STORAGE_LOCALITY_KEY, value);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const toggleSaved = useCallback((id: string) => {
    setSavedIds((prev) => {
      const next = prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id];
      try {
        window.localStorage.setItem(STORAGE_SAVED_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  }, []);

  const isSaved = useCallback((id: string) => savedIds.includes(id), [savedIds]);

  const value = useMemo(
    () => ({ locality, setLocality, userCoords, setUserCoords, savedIds, toggleSaved, isSaved }),
    [locality, setLocality, userCoords, setUserCoords, savedIds, toggleSaved, isSaved],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useNearBite(): AppState {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useNearBite must be used inside NearBiteProvider");
  }
  return ctx;
}
