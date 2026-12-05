import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import Chat from './pages/Chat'
import Board from './pages/Board'
import './styles.css'

const Page = window.location.pathname.startsWith('/owner') ? Board : Chat
createRoot(document.getElementById('root')!).render(<StrictMode><Page /></StrictMode>)
