// src/App.jsx
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import PaymentFlowPage from './pages/PaymentFlowPage';
import MerchantTestForm from './pages/MerchantTestForm';  // новый компонент
import React from 'react';

function App() {
  return (
    <Router>
      <Routes>
        {/* Тестовый маршрут для мерчанта */}
        <Route path="/merchant/test-merchant" element={<MerchantTestForm />} />

        {/* Основной payment flow */}
        <Route path="/merchant" element={<PaymentFlowPage />} />
      </Routes>
    </Router>
  );
}

export default App;


