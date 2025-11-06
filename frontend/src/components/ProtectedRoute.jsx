import React from 'react';
import { Navigate } from 'react-router-dom';
import { useData } from '../store/DataContext';
import { Box, CircularProgress, Typography, Paper, Button } from '@mui/material';
import { CloudUpload } from '@mui/icons-material';

export default function ProtectedRoute({ children }) {
  const { hasData, isLoading } = useData();

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '80vh' }}>
        <CircularProgress />
      </Box>
    );
  }

  if (!hasData) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '80vh' }}>
        <Paper sx={{ p: 4, maxWidth: 500, textAlign: 'center' }}>
          <CloudUpload sx={{ fontSize: 60, color: 'primary.main', mb: 2 }} />
          <Typography variant="h5" gutterBottom>
            No Data Available
          </Typography>
          <Typography color="text.secondary" paragraph>
            Please upload your sales data first to access this feature. The AI needs your historical data to provide insights and recommendations.
          </Typography>
          <Button
            variant="contained"
            component="a"
            href="/upload"
            size="large"
            startIcon={<CloudUpload />}
          >
            Upload Data
          </Button>
        </Paper>
      </Box>
    );
  }

  return children;
}