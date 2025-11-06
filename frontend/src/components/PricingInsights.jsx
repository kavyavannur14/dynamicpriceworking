import React from 'react';
import { Box, Paper, Typography, Grid, Chip, Alert } from '@mui/material';
import { TrendingUp, TrendingDown, CalendarMonth, ShoppingCart } from '@mui/icons-material';

export default function PricingInsights({ result }) {
  if (!result) return null;

  const {
    recommended_price,
    expected_margin,
    category_avg_margin,
    insights = [],
    forecast = {}
  } = result;

  // Format currency
  const formatCurrency = (value) => 
    new Intl.NumberFormat('en-IN', { 
      style: 'currency', 
      currency: 'INR',
      maximumFractionDigits: 2 
    }).format(value);

  // Format percentage
  const formatPercent = (value) => `${value.toFixed(1)}%`;

  return (
    <Box sx={{ mt: 3 }}>
      {/* Main Price Recommendation */}
      <Paper 
        elevation={3}
        sx={{ 
          p: 3, 
          background: 'linear-gradient(45deg, #1a237e 30%, #283593 90%)',
          color: 'white'
        }}
      >
        <Typography variant="h6" gutterBottom>
          AI Recommendation
        </Typography>
        <Typography variant="h3" component="div" sx={{ mb: 2 }}>
          {formatCurrency(recommended_price)}
        </Typography>
        <Grid container spacing={2}>
          <Grid item xs={6}>
            <Typography variant="subtitle2" color="rgba(255,255,255,0.7)">
              Expected Profit Margin
            </Typography>
            <Typography variant="h6">
              {formatPercent(expected_margin)}
            </Typography>
          </Grid>
          <Grid item xs={6}>
            <Typography variant="subtitle2" color="rgba(255,255,255,0.7)">
              Category Average Margin
            </Typography>
            <Typography variant="h6">
              {formatPercent(category_avg_margin)}
            </Typography>
          </Grid>
        </Grid>
      </Paper>

      {/* Business Insights */}
      <Paper sx={{ mt: 3, p: 2 }}>
        <Typography variant="h6" gutterBottom>
          Business Insights
        </Typography>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          {insights.map((insight, idx) => (
            <Chip
              key={idx}
              label={insight}
              color="primary"
              variant="outlined"
              icon={
                insight.includes('higher') ? <TrendingUp /> :
                insight.includes('lower') ? <TrendingDown /> :
                insight.includes('season') ? <CalendarMonth /> :
                <ShoppingCart />
              }
              sx={{ my: 0.5 }}
            />
          ))}
        </Box>
      </Paper>

      {/* Demand Forecast */}
      {forecast.demand && (
        <Paper sx={{ mt: 3, p: 2 }}>
          <Typography variant="h6" gutterBottom>
            Demand Forecast
          </Typography>
          <Grid container spacing={2}>
            <Grid item xs={6}>
              <Typography color="text.secondary" variant="subtitle2">
                Expected Units
              </Typography>
              <Typography variant="h6">
                {Math.round(forecast.demand).toLocaleString()}
              </Typography>
            </Grid>
            <Grid item xs={6}>
              <Typography color="text.secondary" variant="subtitle2">
                Potential Revenue
              </Typography>
              <Typography variant="h6">
                {formatCurrency(forecast.revenue)}
              </Typography>
            </Grid>
          </Grid>
        </Paper>
      )}

      {/* Margin Analysis */}
      {expected_margin && category_avg_margin && (
        <Alert 
          severity={expected_margin >= category_avg_margin ? "success" : "info"}
          sx={{ mt: 3 }}
        >
          {expected_margin >= category_avg_margin ? (
            `This price gives you a healthy ${formatPercent(expected_margin)} margin, above the category average of ${formatPercent(category_avg_margin)}.`
          ) : (
            `This competitive price gives a ${formatPercent(expected_margin)} margin. Category average is ${formatPercent(category_avg_margin)}.`
          )}
        </Alert>
      )}
    </Box>
  );
}