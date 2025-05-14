import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import PaymentFlowPage from './pages/PaymentFlowPage'; // путь к твоему файлу
import React from 'react';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="merchant" element={<PaymentFlowPage />} />
      </Routes>
    </Router>
  );
}

export default App;
