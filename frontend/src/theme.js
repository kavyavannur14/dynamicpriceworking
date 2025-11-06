// In front/src/theme.js
import { createTheme } from '@mui/material/styles';

// Create a theme instance.
const theme = createTheme({
  palette: {
    mode: 'dark', // This gives you the dark mode from your image
    primary: {
      main: '#90caf9', // A nice blue for dark mode
    },
    secondary: {
      main: '#f48fb1', // A pink accent
    },
    background: {
      default: '#121212', // Dark background
      paper: '#1e1e1e',   // Darker card background
    },
    text: {
      primary: '#ffffff',
      secondary: '#b0bec5',
    },
  },
  typography: {
    fontFamily: [
      '-apple-system',
      'BlinkMacSystemFont',
      '"Segoe UI"',
      'Roboto',
      '"Helvetica Neue"',
      'Arial',
      'sans-serif',
    ].join(','),
    h4: {
      fontWeight: 600,
    },
    h5: {
      fontWeight: 600,
    },
  },
});

export default theme;