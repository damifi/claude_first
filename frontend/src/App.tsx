import Documents from './components/Documents'
import StatusIndicator from './components/StatusIndicator'

function App() {
  return (
    <>
      <header>
        <h1>Knowledge Q&amp;A</h1>
        <StatusIndicator />
      </header>
      <main>
        <Documents />
      </main>
    </>
  )
}

export default App
