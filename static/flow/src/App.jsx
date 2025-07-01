// src/App.jsx
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import PaymentFlowPage from './pages/PaymentFlowPage';
import MerchantTestForm from './pages/MerchantTestForm'; 
import React from 'react';
import { ThemeProvider } from './ThemeContext' // custom one you just made

function App() {
  return (
    <ThemeProvider>
    <Router>
      <Routes>
        {/* Тестовый маршрут для мерчанта */}
        <Route path="/merchant/test-merchant" element={<MerchantTestForm />} />

        {/* Основной payment flow */}
        <Route path="/merchant" element={<PaymentFlowPage />} />
      </Routes>
    </Router>
    </ThemeProvider>
  );
}

export default App;


