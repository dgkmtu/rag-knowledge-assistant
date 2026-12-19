import { useState } from 'react'

import OperatorPage from './pages/OperatorPage'
import AdminPage from './pages/AdminPage'

import './App.css'

type Page = 'operator' | 'admin'

export default function App() {
  const [page, setPage] = useState<Page>('operator')

  return (
    <div className="app">
      <header className="app-header">
        <div className="app-title">
          ナレッジアシスタント
        </div>

        <nav className="app-nav">
          <button
            className={page === 'operator' ? 'active' : ''}
            aria-pressed={page === 'operator'}
            onClick={() => setPage('operator')}
          >
            オペレーター
          </button>

          <button
            className={page === 'admin' ? 'active' : ''}
            aria-pressed={page === 'admin'}
            onClick={() => setPage('admin')}
          >
            管理者
          </button>
        </nav>
      </header>

      <main className="app-main">
        {page === 'operator' ? (
          <OperatorPage />
        ) : (
          <AdminPage />
        )}
      </main>
    </div>
  )
}
