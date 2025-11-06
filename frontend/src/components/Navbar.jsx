// In front/src/components/Naavbar.jsx
import React, { useState, useEffect } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { AppBar, Toolbar, Typography, Tabs, Tab, Box } from '@mui/material';

// Helper to link tabs to routes
function LinkTab(props) {
  return (
    <Tab
      component={NavLink}
      to={props.value}
      {...props}
    />
  );
}

export default function Navbar() {
  const location = useLocation();
  // Ensure the initial value is one of the valid paths
  const validPaths = ['/', '/recommend', '/upload'];
  const currentPath = validPaths.includes(location.pathname) ? location.pathname : '/';
  const [value, setValue] = useState(currentPath);

  // This ensures the tab highlight follows the URL
  useEffect(() => {
    setValue(validPaths.includes(location.pathname) ? location.pathname : '/');
  }, [location.pathname]);

  const handleChange = (event, newValue) => {
    setValue(newValue);
  };

  return (
    <AppBar position="static" color="default" sx={{ background: '#1e1e1e' }}>
      <Toolbar>
        <Typography variant="h6" component="div" sx={{ flexGrow: 1, color: '#90caf9', fontWeight: 'bold' }}>
          DynaPrice AI
        </Typography>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={value} onChange={handleChange} textColor="primary" indicatorColor="primary">
            <LinkTab label="Dashboard" value="/" />
            <LinkTab label="Recommender" value="/recommend" />
            <LinkTab label="Upload Data" value="/upload" />
          </Tabs>
        </Box>
      </Toolbar>
    </AppBar>
  );
}