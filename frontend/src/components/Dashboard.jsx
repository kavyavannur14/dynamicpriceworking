// In front/src/components/Dashboard.jsx
import React, { useState, useEffect } from 'react';
import axios from 'axios'; // <-- FIX: Added missing import
import { Paper, Grid, Typography, Box } from '@mui/material';
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, LineChart, Line, CartesianGrid } from 'recharts';

const API_URL = "http://127.0.0.1:5000/api";

// Stat Card Component
function StatCard({ title, value }) {
  return (
    <Paper sx={{ p: 2, display: 'flex', flexDirection: 'column', height: 120 }}>
      <Typography component="h3" variant="h6" color="text.secondary" gutterBottom>
        {title}
      </Typography>
      <Typography component="p" variant="h4">
        {value}
      </Typography>
    </Paper>
  );
}

export default function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [trends, setTrends] = useState(null);
  const [error, setError] = useState("");

  const fetchData = () => {
    setError("");
    // Do not clear overview/trends immediately; use cached values while fetching

    axios.get(`${API_URL}/eda/overview`)
      .then(res => {
        setOverview(res.data);
        try { localStorage.setItem('eda_overview', JSON.stringify(res.data)); } catch (e) {}
      })
      .catch(err => {
        console.error(err);
        setError("Could not fetch overview data. Showing cached data if available.");
      });

    axios.get(`${API_URL}/eda/trends`)
      .then(res => {
        setTrends(res.data);
        try { localStorage.setItem('eda_trends', JSON.stringify(res.data)); } catch (e) {}
      })
      .catch(err => {
        console.error(err);
        setError("Could not fetch trend data. Showing cached data if available.");
      });
  };

  useEffect(() => {
    // Try to load cached data first to avoid losing UI state during navigation/training
    try {
      const cachedOverview = localStorage.getItem('eda_overview');
      const cachedTrends = localStorage.getItem('eda_trends');
      if (cachedOverview) setOverview(JSON.parse(cachedOverview));
      if (cachedTrends) setTrends(JSON.parse(cachedTrends));
    } catch (e) {
      // ignore parse errors
    }

    fetchData();
  }, []); // Fetch on load

  if (error) {
    return <Typography color="error">{error}</Typography>;
  }

  return (
    <Grid container spacing={3}>
      {/* Overview Cards */}
      {overview ? (
        <>
          <Grid item xs={12} sm={6} md={2.4}>
            <StatCard title="Total Revenue" value={`₹${overview.total_revenue.toLocaleString()}`} />
          </Grid>
          <Grid item xs={12} sm={6} md={2.4}>
            <StatCard title="Total Profit" value={`₹${overview.total_profit.toLocaleString()}`} />
          </Grid>
          <Grid item xs={12} sm={6} md={2.4}>
            <StatCard title="Avg. Profit Margin" value={`${overview.avg_profit_margin}%`} />
          </Grid>
          <Grid item xs={12} sm={6} md={2.4}>
            <StatCard title="Total Records" value={overview.total_records.toLocaleString()} />
          </Grid>
          <Grid item xs={12} sm={6} md={2.4}>
            <StatCard title="Categories" value={overview.unique_categories} />
          </Grid>
        </>
      ) : (
        <Grid item xs={12}><Typography>Loading overview data... (Have you uploaded a file?)</Typography></Grid>
      )}

      {/* Charts */}
      {trends ? (
        <>
          <Grid item xs={12} lg={6}>
            <Paper sx={{ p: 2, height: 350 }}>
              <Typography variant="h6" gutterBottom>Category Performance</Typography>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trends.category_performance}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="category" stroke="#b0bec5" />
                  <YAxis stroke="#b0bec5" />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="revenue" fill="#8884d8" />
                  <Bar dataKey="profit" fill="#82ca9d" />
                </BarChart>
              </ResponsiveContainer>
            </Paper>
          </Grid>
          <Grid item xs={12} lg={6}>
            <Paper sx={{ p: 2, height: 350 }}>
              <Typography variant="h6" gutterBottom>Weekly Trends</Typography>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trends.weekly_trend}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="date_str" stroke="#b0bec5" />
                  <YAxis stroke="#b0bec5" />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="revenue" stroke="#8884d8" strokeWidth={2} />
                  <Line type="monotone" dataKey="profit" stroke="#82ca9d" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </Paper>
          </Grid>
        </>
      ) : (
        <Grid item xs={12}><Typography>Loading chart data...</Typography></Grid>
      )}
    </Grid>
  );
}