// In front/src/App.jsx
import React from 'react';
import { HashRouter as Router, Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar';
import Dashboard from './components/Dashboard';
import RecommenderPage from './components/RecommenderPage';
import UploadPage from './components/UploadPage';
import ProtectedRoute from './components/ProtectedRoute';
import { Container, Box } from '@mui/material';
import { DataProvider } from './store/DataContext';

// We don't need App.css anymore if we use MUI
// import './App.css'; 

function App() {
  // const [page, setPage] = useState('dashboard'); // <-- REMOVED THIS, IT CAUSED THE WARNING
  
  return (
    <DataProvider>
      <Router>
        <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
          <Navbar />
          <Container component="main" maxWidth="xl" sx={{ mt: 4, mb: 4, flexGrow: 1 }}>
            <Routes>
              <Route path="/" element={
                <ProtectedRoute>
                  <Dashboard />
                </ProtectedRoute>
              } />
              <Route path="/recommend" element={
                <ProtectedRoute>
                  <RecommenderPage />
                </ProtectedRoute>
              } />
              <Route path="/upload" element={<UploadPage />} />
            </Routes>
          </Container>
        </Box>
      </Router>
    </DataProvider>
  );
}

export default App;