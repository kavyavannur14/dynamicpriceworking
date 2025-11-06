// In front/src/components/UploadPage.jsx
import React, { useState } from "react";
import axios from 'axios'; // <-- Use axios
import { Paper, Typography, Button, Box, CircularProgress, Alert } from '@mui/material';
import UploadFileIcon from '@mui/icons-material/UploadFile';

const API_URL = "http://127.0.0.1:5000/api";

export default function UploadPage() {
  const [file, setFile] = useState(null);
  const [message, setMessage] = useState(null); // {type: 'info', text: '...'}
  const [isLoading, setIsLoading] = useState(false);

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
    setMessage(null); // Clear message on new file
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      setMessage({ type: 'error', text: 'No file selected' });
      return;
    }

    setIsLoading(true);
    setMessage({ type: 'info', text: 'Uploading and processing... This may take several minutes while the AI is training...' });

    const formData = new FormData();
    formData.append("file", file); // 'file' must match your app.py key

    try {
      // Use axios for consistency
      const res = await axios.post(`${API_URL}/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      });
      
      setMessage({ type: 'success', text: `✅ ${res.data.message}` });
      
    } catch (err) {
      console.error(err);
      const errorMsg = err.response?.data?.error || 'Upload failed. Could not connect to backend server.';
      setMessage({ type: 'error', text: `❌ ${errorMsg}` });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Paper sx={{ p: 4, maxWidth: 600, margin: 'auto', mt: 5 }}>
      <Typography variant="h4" component="h1" gutterBottom>
        Upload Your Sales Data
      </Typography>
      <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
        Upload your historical sales data (CSV or Excel). This will automatically trigger demand forecasting and AI model training.
      </Typography>
      <Box component="form" onSubmit={handleUpload}>
        <Button
          variant="outlined"
          component="label"
          fullWidth
          sx={{ mb: 2, py: 1.5 }}
        >
          Choose File
          <input 
            type="file" 
            accept=".csv,.xlsx,.xls" 
            onChange={handleFileChange} 
            hidden 
          />
        </Button>

        {file && (
          <Typography sx={{ mb: 2, fontStyle: 'italic', color: 'text.secondary' }}>
            Selected: {file.name}
          </Typography>
        )}

        <Button 
          type="submit" 
          variant="contained" 
          fullWidth
          disabled={isLoading}
          startIcon={isLoading ? <CircularProgress size={20} color="inherit" /> : <UploadFileIcon />}
          sx={{ py: 1.5, fontSize: '1rem' }}
        >
          {isLoading ? "Uploading & Training..." : "Upload & Run Training"}
        </Button>
      </Box>

      {message && (
        <Alert severity={message.type} sx={{ mt: 3, wordBreak: 'break-word' }}>
          {message.text}
        </Alert>
      )}
    </Paper>
  );
}