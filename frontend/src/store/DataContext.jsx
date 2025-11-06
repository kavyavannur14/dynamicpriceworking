import React, { createContext, useContext, useState, useEffect } from 'react';
import axios from 'axios';

const DataContext = createContext();

export function DataProvider({ children }) {
  const [hasData, setHasData] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Check if data exists on mount
  useEffect(() => {
    checkDataStatus();
  }, []);

  const checkDataStatus = async () => {
    try {
      setIsLoading(true);
      const response = await axios.get('http://127.0.0.1:5000/api/kpis');
      setHasData(true);
    } catch (error) {
      setHasData(false);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <DataContext.Provider value={{ hasData, isLoading, checkDataStatus }}>
      {children}
    </DataContext.Provider>
  );
}

export function useData() {
  return useContext(DataContext);
}