import React, { createContext, useContext, useState } from 'react';

export type SearchEvent = {
  id: number;
  title: string;
  description: string | null;
  start_local: string;
  end_local: string | null;
  lat: number | null;
  lng: number | null;
  categories: string[];
  vibes: string[];
  parent_category: string | null;
};

export type EventResult = {
  event_id: number;
  score: number;
  event: SearchEvent;
};

type ResultsContextType = {
  results: EventResult[];
  vibes: string[];
  searchText: string;
  apiError: string | null;
  setSearchResults: (
    results: EventResult[],
    vibes: string[],
    searchText: string,
    apiError?: string | null
  ) => void;
};

const ResultsContext = createContext<ResultsContextType>({
  results: [],
  vibes: [],
  searchText: '',
  apiError: null,
  setSearchResults: () => {},
});

export function ResultsProvider({ children }: { children: React.ReactNode }) {
  const [results, setResults] = useState<EventResult[]>([]);
  const [vibes, setVibes] = useState<string[]>([]);
  const [searchText, setSearchText] = useState('');
  const [apiError, setApiError] = useState<string | null>(null);

  const setSearchResults = (
    r: EventResult[],
    v: string[],
    text: string,
    error: string | null = null
  ) => {
    setResults(r);
    setVibes(v);
    setSearchText(text);
    setApiError(error);
  };

  return (
    <ResultsContext.Provider value={{ results, vibes, searchText, apiError, setSearchResults }}>
      {children}
    </ResultsContext.Provider>
  );
}

export function useResults() {
  return useContext(ResultsContext);
}
