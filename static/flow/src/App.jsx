// src/App.jsx
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import PaymentFlowPage from './pages/PaymentFlowPage';
import React from 'react';
import { ThemeProvider } from './ThemeContext' 

function App() {
  return (
    <ThemeProvider>
    <Router>
      <Routes>
        {/* Основной payment flow */}
        <Route path="/merchant" element={<PaymentFlowPage />} />
      </Routes>
    </Router>
    </ThemeProvider>
  );
}

export default App;


