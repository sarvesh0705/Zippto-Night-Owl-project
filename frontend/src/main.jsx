import React, { useEffect, useState } from 'react'
import ReactDOM from 'react-dom/client'
import axios from 'axios'
import {
  LayoutDashboard, IndianRupee, FlaskConical, FileText, Menu, X,
  TrendingUp, ShoppingBag, ReceiptText, RotateCcw, Clock3, Moon,
  Download, Mail, MessageCircle, Send
} from 'lucide-react'
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ErrorBar
} from 'recharts'
import './styles.css'

const API = ''

function useApi(path, params = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    axios.get(`${API}${path}`, { params })
      .then(({ data }) => active && setData(data))
      .catch((err) => active && setError(err.response?.data?.detail || err.message))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [path, JSON.stringify(params)])
  return { data, loading, error }
}

function Select({ label, value, options, onChange }) {
  return (
    <label className="block">
      <span className="filter-label">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="filter-select">
        <option value="">All</option>
        {options.map((item) => <option key={item} value={item}>{item}</option>)}
      </select>
    </label>
  )
}

function Loading() {
  return <div className="loading"><span /><span /><span /></div>
}

function State({ error, empty, children }) {
  if (error) return <div className="state error-state"><b>Could not load data</b><span>{error}</span></div>
  if (empty) return <div className="state"><b>No matching data</b><span>Change a filter to continue.</span></div>
  return children
}

function KpiCard({ title, value, icon: Icon, accent }) {
  return (
    <article className="kpi-card">
      <div className={`kpi-icon ${accent}`}><Icon size={18} /></div>
      <div>
        <p>{title}</p>
        <strong>{value}</strong>
      </div>
    </article>
  )
}

function Dashboard({ filters }) {
  const params = { ...filters }
  const kpis = useApi('/kpis', params)
  const trends = useApi('/trends', { ...params, split: 'city' })
  const drill = useApi('/drilldown', { ...params, level: 'city', page: 1, page_size: 20 })

  const trendRows = trends.data || []
  const chartRows = Object.values(trendRows.reduce((acc, row) => {
    acc[row.week] ||= { week: row.week }
    acc[row.week][row.category] = row.orders
    return acc
  }, {}))
  const categories = [...new Set(trendRows.map((row) => row.category))]
  const k = kpis.data
  const rupee = (n) => new Intl.NumberFormat('en-IN', { maximumFractionDigits: 1 }).format(n)

  return (
    <State error={kpis.error || trends.error || drill.error} empty={!kpis.loading && k?.orders === 0}>
      {kpis.loading ? <Loading /> : (
        <>
          <div className="page-heading">
            <div><p className="eyebrow">Night operations</p><h1>Performance overview</h1></div>
          </div>
          <section className="kpi-grid">
            <KpiCard title="Orders" value={k?.orders?.toLocaleString('en-IN')} icon={ShoppingBag} accent="blue" />
            <KpiCard title="GMV" value={`₹${rupee(k?.gmv / 100000)}L`} icon={IndianRupee} accent="violet" />
            <KpiCard title="AOV" value={`₹${rupee(k?.aov)}`} icon={ReceiptText} accent="amber" />
            <KpiCard title="Margin / order" value={`₹${rupee(k?.margin_per_order)}`} icon={TrendingUp} accent="green" />
            <KpiCard title="Repeat rate" value={`${rupee(k?.repeat_rate)}%`} icon={RotateCcw} accent="rose" />
            <KpiCard title="On-time" value={`${rupee(k?.on_time)}%`} icon={Clock3} accent="cyan" />
          </section>
          <section className="card chart-card">
            <div className="card-heading"><div><p className="eyebrow">Weekly trend</p><h2>Orders by city</h2></div></div>
            {trends.loading ? <Loading /> : trendRows.length ? (
              <div className="chart"><ResponsiveContainer>
                <LineChart data={chartRows}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0f7" />
                  <XAxis dataKey="week" tick={{ fill: '#8990a3', fontSize: 12 }} />
                  <YAxis tick={{ fill: '#8990a3', fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  {categories.map((category, index) => (
                    <Line key={category} type="monotone" dataKey={category} stroke={['#5b5ce2','#18a66a','#f59e0b','#ef6a8a'][index % 4]} strokeWidth={2.5} dot={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer></div>
            ) : <div className="state">No trend data</div>}
          </section>
          <section className="card">
            <div className="card-heading"><div><p className="eyebrow">Drill-down</p><h2>City performance</h2></div></div>
            {drill.loading ? <Loading /> : (
              <div className="table-wrap"><table>
                <thead><tr><th>City</th><th>Orders</th><th>GMV</th><th>Margin / order</th></tr></thead>
                <tbody>{(drill.data?.items || []).map((row) => (
                  <tr key={row.city}><td><b>{row.city}</b></td><td>{row.orders.toLocaleString('en-IN')}</td><td>₹{rupee(row.gmv)}</td>
                    <td className={row.margin_per_order < 0 ? 'loss' : 'profit'}>₹{rupee(row.margin_per_order)}</td></tr>
                ))}</tbody>
              </table></div>
            )}
          </section>
        </>
      )}
    </State>
  )
}

function UnitEconomics({ filters }) {
  const economics = useApi('/economics', filters)
  const rows = economics.data || []
  return (
    <State error={economics.error} empty={!economics.loading && rows.length === 0}>
      <div className="page-heading"><div><p className="eyebrow">Profitability</p><h1>Unit economics</h1></div></div>
      {economics.loading ? <Loading /> : (
        <section className="card table-wrap">
          <table><thead><tr><th>City</th><th>Hour band</th><th>Orders</th><th>Margin / order</th></tr></thead>
            <tbody>{rows.map((row) => (
              <tr key={`${row.city}-${row.hour_band}`}><td><b>{row.city}</b></td><td>{row.hour_band}</td><td>{row.orders.toLocaleString('en-IN')}</td>
                <td className={row.margin_per_order < 0 ? 'loss' : 'profit'}>₹{row.margin_per_order.toFixed(2)}</td></tr>
            ))}</tbody>
          </table>
        </section>
      )}
    </State>
  )
}

function Experiment() {
  const experiment = useApi('/experiment')
  const data = experiment.data
  return (
    <State error={experiment.error} empty={!experiment.loading && !data}>
      <div className="page-heading"><div><p className="eyebrow">Causal readout</p><h1>Experiment</h1></div></div>
      {experiment.loading ? <Loading /> : (
        <>
          <section className="kpi-grid experiment-grid">
            {data.metrics.map((metric) => (
              <article className="kpi-card" key={metric.metric}>
                <div><p>{metric.metric}</p><strong>{metric.free.toFixed(4)}</strong><small>Free vs ₹{metric.control.toFixed(4)} control</small></div>
              </article>
            ))}
          </section>
          <section className="card chart-card">
            <div className="card-heading"><div><p className="eyebrow">Weekly novelty</p><h2>Night order lift</h2></div></div>
            <div className="chart"><ResponsiveContainer>
              <BarChart data={data.weekly}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0f7" />
                <XAxis dataKey="week" tick={{ fill:'#8990a3', fontSize:12 }} />
                <YAxis tick={{ fill:'#8990a3', fontSize:12 }} />
                <Tooltip />
                <Bar dataKey="lift_pct" name="Lift %" fill="#5b5ce2" radius={[6,6,0,0]} />
              </BarChart>
            </ResponsiveContainer></div>
          </section>
        </>
      )}
    </State>
  )
}

function Answers() {
  const answers = useApi('/answers')
  return (
    <State error={answers.error} empty={!answers.loading && !answers.data?.answers?.length}>
      <div className="page-heading"><div><p className="eyebrow">Evidence</p><h1>Business answers</h1></div></div>
      {answers.loading ? <Loading /> : (
        <div className="answer-list">{answers.data.answers.map((answer) => (
          <article className="answer-card" key={answer.question}>
            <div>
              <p className="eyebrow">Answer</p>
              <h2>{answer.question}</h2>
              {answer.rows?.length > 0 && (
                <div className="answer-rows">
                  {answer.rows.map((row, index) => (
                    <strong key={index}>{Object.entries(row).map(([key, value]) => `${key}: ${typeof value === 'number' ? value.toLocaleString('en-IN', { maximumFractionDigits: 4 }) : value}`).join('  |  ')}</strong>
                  ))}
                </div>
              )}
            </div>
            <pre>{answer.sql}</pre>
          </article>
        ))}</div>
      )}
    </State>
  )
}

function ReportActions() {
  const status = useApi('/report/status')
  const [emailState, setEmailState] = useState({ loading: false, message: '', error: '' })
  const [downloadError, setDownloadError] = useState('')

  const downloadPdf = async () => {
    setDownloadError('')
    try {
      const response = await axios.get('/report/pdf', { responseType: 'blob' })
      const url = window.URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = 'Zippto-Night-Owl-Report.pdf'
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      setDownloadError(err.response?.data?.detail || err.message)
    }
  }

  const emailPdf = async () => {
    setEmailState({ loading: true, message: '', error: '' })
    try {
      const { data } = await axios.post('/report/email')
      setEmailState({
        loading: false,
        message: `Sent to ${data.recipients.length} recipient${data.recipients.length === 1 ? '' : 's'}.`,
        error: ''
      })
    } catch (err) {
      setEmailState({
        loading: false,
        message: '',
        error: err.response?.data?.detail || err.message
      })
    }
  }

  return (
    <div className="report-actions">
      <p className="eyebrow">Reports</p>
      <button type="button" className="report-button" onClick={downloadPdf}>
        <Download size={16} /><span>Download PDF</span>
      </button>
      <button
        type="button"
        className="report-button"
        onClick={emailPdf}
        disabled={emailState.loading || status.loading || status.error || !status.data?.smtp_configured}
      >
        <Mail size={16} /><span>{emailState.loading ? 'Sending...' : 'Email PDF'}</span>
      </button>
      {status.data && !status.data.smtp_configured && (
        <small className="report-note">SMTP and recipients are not configured.</small>
      )}
      {downloadError && <small className="report-error">{downloadError}</small>}
      {emailState.error && <small className="report-error">{emailState.error}</small>}
      {emailState.message && <small className="report-success">{emailState.message}</small>}
    </div>
  )
}

function RagChat() {
  const status = useApi('/agent/status')
  const [open, setOpen] = useState(true)
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState('')
  const [confirmation, setConfirmation] = useState(null)

  const starterPrompts = [
    'Run question 1',
    'Run question 2',
    'Run question 3',
    'Run question 4',
    'Run question 5',
    'Run question 6',
    'Run question 7',
    'Run question 8',
    'Run question 9',
    'Run question 10',
    'Run question 11',
    'Run question 12',
  ]

  const askText = async (text) => {
    const cleanText = text.trim()
    if (!cleanText || loading) return
    setMessages((old) => [...old, { role: 'user', text: cleanText }])
    setQuestion('')
    setLoading(true)
    try {
      const { data } = await axios.post('/agent/query', { question: cleanText, session_id: sessionId || null })
      if (data.session_id) setSessionId(data.session_id)
      setMessages((old) => [...old, {
        role: 'assistant',
        text: data.answer,
        sources: data.sources || [],
        chart: data.chart || null
      }])
      setConfirmation(data.confirmation || null)
    } catch (err) {
      setMessages((old) => [...old, {
        role: 'assistant',
        text: err.response?.data?.detail || err.message,
        error: true
      }])
    } finally {
      setLoading(false)
    }
  }

  const ask = (event) => {
    event.preventDefault()
    askText(question)
  }

  const askPrompt = (text) => {
    askText(text)
  }

  const resolveAction = async (confirmed) => {
    if (!confirmation) return
    try {
      const path = confirmed ? '/agent/confirm' : '/agent/cancel'
      const { data } = await axios.post(path, { action_id: confirmation.action_id })
      setMessages((old) => [...old, {
        role: 'assistant',
        text: data.message || (data.cancelled ? 'Action cancelled.' : 'Action completed.')
      }])
    } catch (err) {
      setMessages((old) => [...old, {
        role: 'assistant',
        text: err.response?.data?.detail || err.message,
        error: true
      }])
    } finally {
      setConfirmation(null)
    }
  }

  return (
    <div className="rag-chat">
      <button type="button" className="rag-toggle" onClick={() => setOpen((value) => !value)}>
        <MessageCircle size={17} />
        <span>Ask Zippto</span>
        <span className={status.data?.configured ? 'rag-dot ready' : 'rag-dot'} />
      </button>
      {open && (
        <div className="rag-panel">
          <div className="rag-heading">
            <div><b>Zippto Analytics Agent</b><small>{status.data?.configured ? 'OpenAI connected - 12 questions ready' : 'Offline mode - 12 questions ready'}</small></div>
            <button type="button" className="rag-close" onClick={() => setOpen(false)} aria-label="Close chat"><X size={16} /></button>
          </div>
          <div className="rag-messages">
            {messages.length === 0 && (
              <div className="rag-empty">
                <b>How can I help?</b>
                <p>Choose a use-case question:</p>
                <div className="rag-prompts">
                  {starterPrompts.map((prompt, index) => (
                    <button type="button" key={prompt} onClick={() => askPrompt(prompt)}>
                      <span>{index + 1}</span>{prompt.replace('Run ', '')}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message, index) => (
              <div className={`rag-message ${message.role}`} key={index}>
                <p>{message.text}</p>
                {message.sources?.length > 0 && (
                  <div className="rag-sources">
                    {message.sources.map((source) => <span key={source.name}>{source.name}</span>)}
                  </div>
                )}
                {message.chart && (
                  <div className="rag-chart">
                    <ResponsiveContainer width="100%" height={150}>
                      {message.chart.type === 'line' ? (
                        <LineChart data={message.chart.data}>
                          <XAxis dataKey={message.chart.xKey} hide />
                          <YAxis hide />
                          <Tooltip />
                          <Line type="monotone" dataKey={message.chart.yKey} stroke="#6062d8" />
                        </LineChart>
                      ) : (
                        <BarChart data={message.chart.data}>
                          <XAxis dataKey={message.chart.xKey} hide />
                          <YAxis hide />
                          <Tooltip />
                          <Bar dataKey={message.chart.yKey} fill="#6062d8" radius={[4,4,0,0]} />
                        </BarChart>
                      )}
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            ))}
            {loading && <div className="rag-thinking">Thinking...</div>}
          </div>
          {confirmation && (
            <div className="rag-confirm">
              <p>{confirmation.message}</p>
              <button type="button" onClick={() => resolveAction(true)}>Confirm</button>
              <button type="button" onClick={() => resolveAction(false)}>Cancel</button>
            </div>
          )}
          <form className="rag-input" onSubmit={ask}>
            <input
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask a question"
              aria-label="Ask Zippto"
            />
            <button type="submit" disabled={loading || !question.trim()} aria-label="Send">
              <Send size={15} />
            </button>
          </form>
        </div>
      )}
    </div>
  )
}

function App() {
  const [page, setPage] = useState('Dashboard')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [filters, setFilters] = useState({ city:'', hour_band:'', week:'', experiment_group:'' })
  const options = useApi('/options')
  const nav = [
    ['Dashboard', LayoutDashboard], ['Unit Economics', IndianRupee],
    ['Experiment', FlaskConical], ['Answers', FileText]
  ]
  const setFilter = (key, value) => setFilters((old) => ({ ...old, [key]: value }))

  return (
    <div className="app-shell">
      <aside className={mobileOpen ? 'sidebar open' : 'sidebar'}>
        <div className="brand"><div className="brand-mark"><Moon size={21} fill="currentColor" /></div><div><b>Zippto</b><span>Night Owl</span></div><button className="close-nav" onClick={() => setMobileOpen(false)}><X /></button></div>
        <nav>{nav.map(([name, Icon]) => (
          <button key={name} className={page === name ? 'nav-item active' : 'nav-item'} onClick={() => { setPage(name); setMobileOpen(false) }}>
            <Icon size={18} /><span>{name}</span>
          </button>
        ))}</nav>
        <div className="filters">
          <p className="eyebrow">Filters</p>
          <Select label="City" value={filters.city} options={options.data?.city || []} onChange={(v) => setFilter('city', v)} />
          <Select label="Hour band" value={filters.hour_band} options={options.data?.hour_band || []} onChange={(v) => setFilter('hour_band', v)} />
          <Select label="Week" value={filters.week} options={options.data?.week || []} onChange={(v) => setFilter('week', v)} />
          <Select label="Experiment group" value={filters.experiment_group} options={options.data?.experiment_group || []} onChange={(v) => setFilter('experiment_group', v)} />
        </div>
        <ReportActions />
        <RagChat />
      </aside>
      {mobileOpen && <button className="backdrop" aria-label="Close menu" onClick={() => setMobileOpen(false)} />}
      <main>
        <button className="menu-button" onClick={() => setMobileOpen(true)}><Menu /></button>
        {page === 'Dashboard' && <Dashboard filters={filters} />}
        {page === 'Unit Economics' && <UnitEconomics filters={filters} />}
        {page === 'Experiment' && <Experiment />}
        {page === 'Answers' && <Answers />}
      </main>
    </div>
  )
}

ReactDOM.createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)
