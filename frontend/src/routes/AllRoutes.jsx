import { Home } from '@/pages/Home'
import { Sidebar } from '@/components/page/sidebar/SideBar'
import React from 'react'
import { Route, Routes } from 'react-router-dom'
import { LoginPage } from '@/pages/Login'

export const AllRoutes = () => {
  
  return (
    <Routes>
        <Route path='/' element={<Sidebar />} />
        <Route path='/login' element={<LoginPage />} />
        <Route path='/home' element={<Home />} />
    </Routes>
  )
}
