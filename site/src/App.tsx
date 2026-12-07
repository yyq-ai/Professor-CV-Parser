import { Route, Routes } from 'react-router-dom'
import { Navigate } from 'react-router-dom'
import { CvProvider } from './data/CvProvider'
import Navbar from './components/layout/Navbar'
import Footer from './components/layout/Footer'
import ErrorBoundary from './components/ui/ErrorBoundary'
import HomePage from './pages/HomePage'
import PublicationsPage from './pages/PublicationsPage'
import TeachingPage from './pages/TeachingPage'
import ActivitiesPage from './pages/ActivitiesPage'
import AwardsPage from './pages/AwardsPage'
import PatentsPage from './pages/PatentsPage'
import FundingPage from './pages/FundingPage'
import CvPage from './pages/CvPage'
import EntriesPage from './pages/EntriesPage'
import NotFoundPage from './pages/NotFoundPage'

export default function App() {
  return (
    <CvProvider>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Navbar />
      <ErrorBoundary>
        <Routes>
          <Route path="/" element={<HomePage />} />
          {/* 研究兴趣已并入首页，旧地址重定向，避免外部链接失效 */}
          <Route path="/research" element={<Navigate to="/" replace />} />
          <Route path="/publications" element={<PublicationsPage />} />
          <Route path="/teaching" element={<TeachingPage />} />
          <Route path="/activities" element={<ActivitiesPage />} />
          <Route path="/awards" element={<AwardsPage />} />
          <Route path="/patents" element={<PatentsPage />} />
          <Route path="/funding" element={<FundingPage />} />
          <Route path="/cv" element={<CvPage />} />
          {/* 条目索引：给 Pages CMS 查 uid 用，不进导航 */}
          <Route path="/entries" element={<EntriesPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </ErrorBoundary>
      <Footer />
    </CvProvider>
  )
}
