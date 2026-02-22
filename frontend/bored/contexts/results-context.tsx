import React, { createContext, useContext, useState } from 'react';

export type OpeningPeriod = {
  open: { day: number; hour: number; minute: number };
  close: { day: number; hour: number; minute: number } | null;
};

export type OpeningHours = {
  periods: OpeningPeriod[];
  weekday_text: string[];
} | null;

export type EventResult = {
  event_id: number;
  score: number;
  distance_km: number | null;
  why: string[];
  event: {
    id: number;
    title: string;
    description: string;
    start_local: string;
    end_local: string;
    lat: number | null;
    lng: number | null;
    categories: string[];
    opening_hours: OpeningHours;
    is_open: boolean | null; // true=open, false=closed, null=no data
  };
};

type ResultsContextType = {
  results: EventResult[];
  setResults: (results: EventResult[]) => void;
  searchTags: string[];
  setSearchTags: (tags: string[]) => void;
  isLoading: boolean;
  setIsLoading: (loading: boolean) => void;
};

const ResultsContext = createContext<ResultsContextType>({
  results: [],
  setResults: () => {},
  searchTags: [],
  setSearchTags: () => {},
  isLoading: false,
  setIsLoading: () => {},
});

export function ResultsProvider({ children }: { children: React.ReactNode }) {
  const [results, setResults] = useState<EventResult[]>([]);
  const [searchTags, setSearchTags] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  return (
    <ResultsContext.Provider value={{ results, setResults, searchTags, setSearchTags, isLoading, setIsLoading }}>
      {children}
    </ResultsContext.Provider>
  );
}

export function useResults() {
  return useContext(ResultsContext);
}
