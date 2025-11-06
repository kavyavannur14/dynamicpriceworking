import React from 'react';
import { Paper, Typography, Box, LinearProgress } from '@mui/material';
import { Rocket, TrendingUp, Check } from '@mui/icons-material';

const TrainingProgress = ({ report = [] }) => {
  // Extract business metrics from the training log
  const getMetrics = () => {
    const metrics = {
      totalProfit: 0,
      avgMargin: 0,
      isComplete: false
    };

    report.forEach(line => {
      if (line.includes("Model Performance - Profit: $")) {
        metrics.totalProfit = parseFloat(
          line.split("$")[1].replace(/,/g, "")
        );
      } else if (line.includes("Average Product Margin:")) {
        metrics.avgMargin = parseFloat(
          line.split(":")[1].trim().replace("%", "")
        );
      } else if (line.includes("Training complete")) {
        metrics.isComplete = true;
      }
    });

    return metrics;
  };

  const metrics = getMetrics();

  return (
    <Paper sx={{ p: 3, mt: 3, backgroundColor: 'background.paper' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
        <Rocket sx={{ mr: 1, color: 'primary.main' }} />
        <Typography variant="h6">
          AI Training Progress
        </Typography>
      </Box>

      {report.length === 0 ? (
        <Typography color="text.secondary">
          No training data available. Upload your data to begin optimization.
        </Typography>
      ) : (
        <>
          <Box sx={{ my: 3 }}>
            {!metrics.isComplete && <LinearProgress sx={{ mb: 2 }} />}
            
            {metrics.isComplete ? (
              <Box sx={{ display: 'flex', alignItems: 'center', color: 'success.main', mb: 2 }}>
                <Check sx={{ mr: 1 }} />
                <Typography>Training Complete</Typography>
              </Box>
            ) : (
              <Typography color="text.secondary">
                Training in progress... The AI is learning from your data.
              </Typography>
            )}
          </Box>

          <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap' }}>
            <Paper 
              variant="outlined" 
              sx={{ p: 2, flex: 1, minWidth: 200 }}
            >
              <Typography color="text.secondary" variant="body2">
                Model Performance
              </Typography>
              <Typography variant="h6" sx={{ color: 'primary.main' }}>
                ${metrics.totalProfit.toLocaleString()}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                Simulated Profit
              </Typography>
            </Paper>

            <Paper 
              variant="outlined" 
              sx={{ p: 2, flex: 1, minWidth: 200 }}
            >
              <Typography color="text.secondary" variant="body2">
                Average Margin
              </Typography>
              <Typography variant="h6" sx={{ color: 'success.main' }}>
                {metrics.avgMargin.toFixed(1)}%
              </Typography>
              <Typography variant="caption" color="text.secondary">
                Target Product Margin
              </Typography>
            </Paper>
          </Box>

          {metrics.isComplete && (
            <Box sx={{ mt: 3, display: 'flex', alignItems: 'center' }}>
              <TrendingUp sx={{ mr: 1, color: 'success.main' }} />
              <Typography color="success.main">
                Your AI pricing model is ready to use
              </Typography>
            </Box>
          )}
        </>
      )}
    </Paper>
  );
};

export default TrainingProgress;