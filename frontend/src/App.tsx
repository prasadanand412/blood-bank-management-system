import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom"
import { Analytics } from '@vercel/analytics/react'
import Login from "./pages/Login"
import DashboardLayout from "./layouts/DashboardLayout"
import Dashboard from "./pages/Dashboard"

import Donors from "./pages/Donors"
import Requests from "./pages/Requests"
import Inventory from "./pages/Inventory"

import Settings from "./pages/Settings"

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<Login />} />
        
        <Route path="/dashboard" element={<DashboardLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="donors" element={<Donors />} />
          <Route path="inventory" element={<Inventory />} />
          <Route path="requests" element={<Requests />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
      <Analytics />
    </BrowserRouter>
  )
}

export default App
