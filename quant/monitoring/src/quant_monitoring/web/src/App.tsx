import { useState } from 'react'
import { AlertsPanel } from './components/AlertsPanel'
import { OrdersTable } from './components/OrdersTable'
import { PositionsTable } from './components/PositionsTable'
import { StrategyList } from './components/StrategyList'

const TABS = ['Strategies', 'Positions', 'Orders', 'Alerts'] as const
type Tab = (typeof TABS)[number]

function App() {
  const [tab, setTab] = useState<Tab>('Strategies')

  return (
    <div className="mx-auto min-h-screen max-w-5xl p-6 font-sans text-gray-900">
      <h1 className="mb-4 text-xl font-semibold">Quant monitoring</h1>
      <nav className="mb-6 flex gap-1 border-b border-gray-200">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`px-3 py-2 text-sm ${
              tab === t
                ? 'border-b-2 border-blue-600 font-semibold text-blue-700'
                : 'text-gray-500'
            }`}
          >
            {t}
          </button>
        ))}
      </nav>
      <main>
        {tab === 'Strategies' && <StrategyList />}
        {tab === 'Positions' && <PositionsTable />}
        {tab === 'Orders' && <OrdersTable />}
        {tab === 'Alerts' && <AlertsPanel />}
      </main>
    </div>
  )
}

export default App
