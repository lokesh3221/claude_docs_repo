import React from 'react';
import ReactDOM from 'react-dom/client';
import './globals.css';
import App from './App';

const saved = localStorage.getItem('rca-theme');
if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
  document.body.classList.add('dark');
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
