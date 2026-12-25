import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from './auth/AuthProvider'
import { RedirectIfSignedIn, RequireRole, RootRedirect } from './auth/RequireRole'
import { Shell } from './components/Shell'
import { CandidateHome, RecruiterHome } from './pages/Home'
import { Login } from './pages/Login'
import { NotFound } from './pages/NotFound'
import { Signup } from './pages/Signup'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Shell />}>
            <Route path="/" element={<RootRedirect />} />
            <Route element={<RedirectIfSignedIn />}>
              <Route path="/login" element={<Login />} />
              <Route path="/signup" element={<Signup />} />
            </Route>
            <Route element={<RequireRole role="candidate" />}>
              <Route path="/candidate" element={<CandidateHome />} />
            </Route>
            <Route element={<RequireRole role="recruiter" />}>
              <Route path="/recruiter" element={<RecruiterHome />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
