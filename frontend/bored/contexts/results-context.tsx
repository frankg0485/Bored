import React, { createContext, useContext, useState } from 'react';

export type EventResult = {
  event_id: number;
  score: number;
  why: string;
  event: {
    id: number;
    title: string;
    description: string;
    start_local: string;
    end_local: string;
    lat: number | null;
    lng: number | null;
    categories: string[];
    vibes: string[];
    parent_category: string | null;
  };
};

type ResultsContextType = {
  results: EventResult[];
  setResults: (results: EventResult[]) => void;
  isLoading: boolean;
  setIsLoading: (loading: boolean) => void;
};

const ResultsContext = createContext<ResultsContextType>({
  results: [],
  setResults: () => {},
  isLoading: false,
  setIsLoading: () => {},
});

export function ResultsProvider({ children }: { children: React.ReactNode }) {
  const [results, setResults] = useState<EventResult[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  return (
    <ResultsContext.Provider value={{ results, setResults, isLoading, setIsLoading }}>
      {children}
    </ResultsContext.Provider>
  );
}

export function useResults() {
  return useContext(ResultsContext);
}
