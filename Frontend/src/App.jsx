import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Userpri from './components/Userpri'
import UserLayout from './components/UserLayout'
import GithubCallback from './pages/GithubCallback'
import Dashboard from './pages/Dashboard'
import Analysis from './pages/Analysis'
import RepoPage from './pages/RepoPage'
import Repos from './pages/Repos'
import Notifications from './pages/Notifications'

function App() {
  return (
    <div>
      <BrowserRouter>
      <Routes>
        <Route path='/' element={<GithubCallback/>}/>
        <Route path='/login' element={<Navigate to='/' replace />}/>

        <Route element={<Userpri><UserLayout /></Userpri>}>
          <Route path='/dashboard' element={<Dashboard/>}/>
          <Route path='/repos' element={<Repos/>}/>
          <Route path='/analysis/:owner/:name' element={<Analysis/>}/>
          <Route path='/repo/:owner/:name' element={<RepoPage/>}/>
          <Route path='/notifications' element={<Notifications/>}/>
        </Route>

        <Route path='*' element={<h1>No Such Router Exist</h1>} />
      </Routes>
      </BrowserRouter>
    </div>
  )
}

export default App
