// In front/src/components/RecommenderPage.jsx
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Paper, Grid, Typography, TextField, Button, Box, CircularProgress, Alert } from '@mui/material';
import PricingInsights from './PricingInsights';
import TrainingProgress from './TrainingProgress';

const API_URL = "http://127.0.0.1:5000/api";

export default function RecommenderPage() {
  const [formData, setFormData] = useState({
    category: 'Clothing', // Default for demo
    cost: '50',
    competitor_price_1: '100',
    competitor_price_2: '105',
  });
  const [result, setResult] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState(null); // {type: 'success', text: '...'}
  const [report, setReport] = useState([]);

  // Fetch Training Report
  const fetchReport = () => {
    setReport([]);
    axios.get(`${API_URL}/training_report`)
      .then(res => {
        if (res.data.report) setReport(res.data.report);
      })
      .catch(() => setReport(["Could not load training report."]));
  };

  useEffect(() => {
    fetchReport();
  }, []); // Fetch on load

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setMessage(null);
    setResult(null);

    try {
      const payload = {
        cost: parseFloat(formData.cost),
        category: formData.category,
        competitor_prices: [
          parseFloat(formData.competitor_price_1),
          parseFloat(formData.competitor_price_2)
        ]
      };

      const res = await axios.post(`${API_URL}/recommend_price`, payload); // <-- FIX: axios
      setResult(res.data);
      setMessage({ type: 'success', text: 'Price recommendation generated successfully!' });
    } catch (err) {
      console.error(err);
      const errorMsg = err.response?.data?.error || 'Error fetching recommendation. Is the model trained?';
      setMessage({ type: 'error', text: errorMsg });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Grid container spacing={3}>
      {/* Recommender Form */}
      <Grid item xs={12} md={5}>
        <Paper sx={{ p: 3 }}>
          <Typography variant="h5" component="h2" gutterBottom color="primary">
            🚀 Get a Price Recommendation
          </Typography>
          <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
            Enter live data to get an AI-powered price.
          </Typography>
          <Box component="form" onSubmit={handleSubmit} noValidate sx={{ mt: 1 }}>
            <TextField
              margin="normal"
              required
              fullWidth
              label="Product Category"
              name="category"
              value={formData.category}
              onChange={handleChange}
            />
            <TextField
              margin="normal"
              required
              fullWidth
              label="Your Cost (per unit)"
              name="cost"
              type="number"
              value={formData.cost}
              onChange={handleChange}
            />
            <TextField
              margin="normal"
              required
              fullWidth
              label="Competitor 1 Price"
              name="competitor_price_1"
              type="number"
              value={formData.competitor_price_1}
              onChange={handleChange}
            />
            <TextField
              margin="normal"
              fullWidth
              label="Competitor 2 Price"
              name="competitor_price_2"
              type="number"
              value={formData.competitor_price_2}
              onChange={handleChange}
            />
            <Button
              type="submit"
              fullWidth
              variant="contained"
              sx={{ mt: 3, mb: 2, py: 1.5 }}
              disabled={isLoading}
            >
              {isLoading ? <CircularProgress size={24} /> : 'Get Recommendation'}
            </Button>
          </Box>
          
          {message && (
            <Alert severity={message.type} sx={{ mt: 2, wordBreak: 'break-word' }}>{message.text}</Alert>
          )}

          {/* Use the new PricingInsights component */}
          {result && <PricingInsights result={result} />}
        </Paper>
      </Grid>
      
      {/* Training Progress */}
      <Grid item xs={12} md={7}>
        <TrainingProgress report={report} />
      </Grid>
    </Grid>
  );
}