import React, { createContext, useContext, useState } from 'react';

type UserContextType = {
  userId: string | null;
  displayName: string | null;
  setUser: (userId: string, displayName: string) => void;
  clearUser: () => void;
};

const UserContext = createContext<UserContextType>({
  userId: null,
  displayName: null,
  setUser: () => {},
  clearUser: () => {},
});

export function UserProvider({ children }: { children: React.ReactNode }) {
  const [userId, setUserId] = useState<string | null>(null);
  const [displayName, setDisplayName] = useState<string | null>(null);

  const setUser = (id: string, name: string) => {
    setUserId(id);
    setDisplayName(name);
  };

  const clearUser = () => {
    setUserId(null);
    setDisplayName(null);
  };

  return (
    <UserContext.Provider value={{ userId, displayName, setUser, clearUser }}>
      {children}
    </UserContext.Provider>
  );
}

export function useUser() {
  return useContext(UserContext);
}
