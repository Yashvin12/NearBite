"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useAuth } from "@/components/AuthProvider";
import { fetchFavourites, isPreviewMode, toggleFavouriteApi } from "@/lib/api";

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
  const { user, token } = useAuth();
  const [locality, setLocalityState] = useState("Deccan");
  const [userCoords, setUserCoords] = useState<GeoPoint | null>(null);
  const [savedIds, setSavedIds] = useState<string[]>([]);

  useEffect(() => {
    try {
      const storedLocality = window.localStorage.getItem(STORAGE_LOCALITY_KEY);
      if (storedLocality) {
        setLocalityState(storedLocality);
      }
    } catch {
      // Ignore storage errors in restricted browsing modes
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (!isPreviewMode() && token && user?.role === "customer") {
      fetchFavourites(token)
        .then((items) => {
          if (!cancelled) {
            setSavedIds(items.map((item) => item.mess_slug));
          }
        })
        .catch((err: unknown) => {
          console.warn("Could not load favourites from server", err);
        });
      return () => {
        cancelled = true;
      };
    }

    try {
      const storedSaved = window.localStorage.getItem(STORAGE_SAVED_KEY);
      if (storedSaved) {
        const parsed = JSON.parse(storedSaved) as unknown;
        if (Array.isArray(parsed)) {
          setSavedIds(parsed.filter((v): v is string => typeof v === "string"));
        }
      }
    } catch {
      // Ignore storage errors
    }
    return () => {
      cancelled = true;
    };
  }, [token, user?.role]);

  const setLocality = useCallback((value: string) => {
    setLocalityState(value);
    setUserCoords(null);
    try {
      window.localStorage.setItem(STORAGE_LOCALITY_KEY, value);
    } catch {
      // Ignore storage errors
    }
  }, []);

  const toggleSaved = useCallback(
    (id: string) => {
      if (!isPreviewMode() && token && user?.role === "customer") {
        setSavedIds((prev) =>
          prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
        );
        toggleFavouriteApi(token, id)
          .then((result) => {
            setSavedIds((prev) => {
              const without = prev.filter((item) => item !== result.mess_slug);
              return result.is_favourite ? [...without, result.mess_slug] : without;
            });
          })
          .catch((err: unknown) => {
            console.warn("Could not update favourite; resyncing", err);
            void fetchFavourites(token)
              .then((items) => setSavedIds(items.map((item) => item.mess_slug)))
              .catch((syncErr: unknown) => {
                console.warn("Could not resync favourites", syncErr);
              });
          });
        return;
      }

      setSavedIds((prev) => {
        const next = prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id];
        try {
          window.localStorage.setItem(STORAGE_SAVED_KEY, JSON.stringify(next));
        } catch {
          // Ignore storage errors
        }
        return next;
      });
    },
    [token, user?.role],
  );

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
