import React from 'react';
import { Routes, Route } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import Obligor from './pages/Obligor';
import FIDCPool from './pages/FIDCPool';
import ABSDeal from './pages/ABSDeal';
import AlertCenter from './pages/AlertCenter';
import NewAssessment from './pages/NewAssessment';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/obligor/:nei" element={<Obligor />} />
      <Route path="/pool/:fidcId" element={<FIDCPool />} />
      <Route path="/deal/:dealId" element={<ABSDeal />} />
      <Route path="/alerts" element={<AlertCenter />} />
      <Route path="/assess" element={<NewAssessment />} />
    </Routes>
  );
}
