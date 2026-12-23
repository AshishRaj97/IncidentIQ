import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import { Link, NavLink, Route, Routes, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BarChart3, Check, ChevronRight, CircleAlert, Clock3, Command, Cpu, FileJson, FileText, Gauge, GitBranch, Layers3, LoaderCircle, LockKeyhole, Menu, Network, Radar, ShieldCheck, Sparkles, UploadCloud, X } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getDashboard, getDataset, getJob, getReport, uploadFile } from './api'
import type { DashboardData, Job, Widget } from './types'

const navItems = [{to:'/',label:'Overview'},{to:'/platform',label:'Platform'},{to:'/upload',label:'Upload'}]
function Brand(){return <Link to="/" className="brand"><span className="brand-mark"><Activity size={19}/></span><span>incident<span className="brand-strong">iq</span><small>APPLICATION INTELLIGENCE</small></span></Link>}
function Header(){return <header className="topbar"><Brand/><nav>{navItems.map(n=><NavLink key={n.to} to={n.to} end={n.to==='/'}>{n.label}</NavLink>)}</nav><Link className="header-cta" to="/upload">Start analysis <ArrowUpRight size={15}/></Link></header>}
function Footer(){return <footer className="footer"><Brand/><span>Application incident investigation · File-based demo</span><span className="footer-status"><i/> API-driven analysis</span></footer>}
function Shell({children}:{children:ReactNode}){return <div className="app-shell"><Header/>{children}<Footer/></div>}
function Eyebrow({children}:{children:ReactNode}){return <div className="eyebrow"><span/>{children}</div>}
function SectionTitle({eyebrow,title,body}:{eyebrow:string;title:string;body?:string}){return <div className="section-title"><Eyebrow>{eyebrow}</Eyebrow><h2>{title}</h2>{body&&<p>{body}</p>}</div>}

function Home(){return <Shell><main>
  <section className="hero wrap">
    <div className="hero-copy"><Eyebrow>APPLICATION INCIDENT INTELLIGENCE</Eyebrow><h1>See the signal.<br/><em>Understand the incident.</em></h1>
      <p className="hero-lead">Turn application logs into structured evidence, operational insights and clear investigation reports.</p>
      <div className="hero-actions"><Link to="/upload" className="button button-primary">Analyze application logs <ArrowRight size={16}/></Link><Link to="/platform" className="button button-quiet">Explore the platform <ChevronRight size={16}/></Link></div>
      <div className="hero-proof"><span><ShieldCheck size={15}/> Evidence-led analysis</span><span><Layers3 size={15}/> Multi-format ingestion</span><span><Cpu size={15}/> Python + AI investigation</span></div>
    </div>
    <div className="hero-visual">
      <div className="visual-top"><span><i/> SYSTEM OVERVIEW</span><span>DEMO ENVIRONMENT</span></div>
      <div className="visual-main"><div className="visual-orbit orbit-one"/><div className="visual-orbit orbit-two"/><div className="core-symbol"><Activity size={35}/></div><div className="orbit-node node-a"><CircleAlert size={15}/><b>Signal</b></div><div className="orbit-node node-b"><GitBranch size={15}/><b>Correlate</b></div><div className="orbit-node node-c"><FileText size={15}/><b>Investigate</b></div></div>
      <div className="visual-bottom"><div><small>INGEST</small><b>Structured logs</b></div><ArrowRight size={15}/><div><small>ANALYZE</small><b>Evidence engine</b></div><ArrowRight size={15}/><div><small>EXPLAIN</small><b>Investigation</b></div></div>
    </div>
  </section>
  <section className="wrap trust-strip"><span>BUILT FOR ENGINEERING TEAMS</span><div><span>OBSERVABILITY</span><span>INCIDENT RESPONSE</span><span>APPLICATION RELIABILITY</span><span>ROOT CAUSE ANALYSIS</span></div></section>
  <section className="section wrap"><SectionTitle eyebrow="THE WORKFLOW" title="From raw events to a clearer picture." body="IncidentIQ combines deterministic analysis with AI-assisted investigation. Every finding starts with the evidence in your data."/>
    <div className="process-grid">
      {[{n:'01',icon:FileJson,title:'Ingest',body:'Upload JSON, JSONL, CSV, TSV, XLSX or plain-text application logs.'},{n:'02',icon:GitBranch,title:'Normalize',body:'Discover fields, map them to a canonical schema and preserve additional data.'},{n:'03',icon:BarChart3,title:'Analyze',body:'Calculate error, HTTP, latency, service, trace and time-based insights.'},{n:'04',icon:Sparkles,title:'Investigate',body:'Use AI to examine evidence, test hypotheses and produce a technical report.'}].map(x=><article className="process-card" key={x.n}><div className="process-number">{x.n}</div><x.icon size={21}/><h3>{x.title}</h3><p>{x.body}</p></article>)}
    </div>
  </section>
  <section className="feature-band"><div className="wrap feature-layout"><div><Eyebrow>BUILT AROUND EVIDENCE</Eyebrow><h2>Not another wall of logs.</h2><p>Surface what matters with a dashboard that adapts to the fields and signals available in each dataset. Missing data means a missing widget — never a fabricated metric.</p><Link to="/upload" className="text-link">Explore your dataset <ArrowRight size={15}/></Link></div><div className="feature-list"><div><span>01</span><b>Field-aware dashboards</b><small>Charts appear only when the underlying data supports them.</small></div><div><span>02</span><b>Traceable findings</b><small>Separate observed facts, correlations and root-cause hypotheses.</small></div><div><span>03</span><b>Useful even without AI</b><small>Python analysis powers the dashboard if the investigation model is unavailable.</small></div></div></div></section>
  <section className="section wrap future-section"><SectionTitle eyebrow="PRODUCT DIRECTION" title="A foundation for incident intelligence." body="The current demo focuses on uploaded log files. Continuous monitoring and live integrations are planned capabilities, not active features."/><div className="future-pills"><span className="available"><i/> Available now · JSON log analysis</span><span>Planned · OpenTelemetry</span><span>Planned · Prometheus / Sentry</span><span>Planned · Live alerting</span></div></section>
  <section className="bottom-cta wrap"><div><Eyebrow>START WITH YOUR DATA</Eyebrow><h2>Make the next investigation clearer.</h2><p>Upload a JSON log file and let IncidentIQ organize the evidence.</p></div><Link to="/upload" className="button button-primary">Start an investigation <ArrowRight size={16}/></Link></section>
</main></Shell>}

function Platform(){return <Shell><main className="wrap page-main"><div className="page-heading"><Eyebrow>PLATFORM</Eyebrow><h1>One workflow.<br/><em>Four investigation stages.</em></h1><p>Understand what IncidentIQ does today, how to run an analysis and where the platform is heading.</p></div>
  <div className="platform-steps">{[{icon:UploadCloud,title:'01 · Upload',tag:'Available',text:'Upload one JSON file per run. The current demo accepts JSON, JSONL, CSV, TSV, XLSX or plain-text application logs.'},{icon:GitBranch,title:'02 · Map & normalize',tag:'Available',text:'The system discovers source fields and asks Gemini to map them to the canonical schema. Additional and uncertain fields are retained.'},{icon:Gauge,title:'03 · Analyze',tag:'Available',text:'Python analysis calculates error patterns, HTTP status distribution, latency percentiles, service comparisons, time windows and trace coverage.'},{icon:FileText,title:'04 · Investigate',tag:'Available',text:'The Gemini agent receives the calculated insights and can call approved evidence-retrieval tools before writing the report.'}].map(s=><article className="platform-step" key={s.title}><s.icon size={22}/><div><h3>{s.title}</h3><p>{s.text}</p></div><span className="tag-live">{s.tag}</span></article>)}</div>
  <div className="two-col-section"><div><Eyebrow>INPUT REQUIREMENTS</Eyebrow><h2>Bring your own log structure.</h2><p>Field names do not need to match the canonical schema. IncidentIQ discovers source fields and maps them based on names, types and sample values.</p><div className="code-sample"><div><span>EXAMPLE JSON</span><span>ONE FILE · JSON</span></div><pre>{`[
  {
    "time": "2026-10-01T08:00:07Z",
    "level": "ERROR",
    "service": "payment-api",
    "status": 500,
    "latency": 4216,
    "exception": "GatewayTimeout"
  }
]`}</pre></div></div><div className="schema-panel"><h3>Canonical schema</h3><p>Mapped fields are aligned to a shared structure for analysis.</p>{['Event identity & timestamp','Service & environment','Severity & event message','Host & infrastructure','Trace / span identifiers','HTTP method, status & duration','Exception & stack trace','Metrics & incident references'].map((v,i)=><div className="schema-row" key={v}><Check size={14}/>{v}</div>)}</div></div>
  <div className="capability-grid"><div><Eyebrow>AVAILABLE IN THIS DEMO</Eyebrow><h2>What works today</h2>{['JSON file ingestion','Dynamic field discovery','AI-assisted schema mapping','Canonical record normalization','Python-based analysis','AI-assisted investigation report'].map(x=><p className="capability-item"><Check size={15}/>{x}</p>)}</div><div className="planned-panel"><Eyebrow>PLANNED ROADMAP</Eyebrow><h2>Where it can go next</h2>{['Continuous application monitoring','OpenTelemetry / Prometheus / Sentry integrations','Live anomaly detection and alerting','Notifications and incident lifecycle management'].map(x=><p className="capability-item"><Clock3 size={15}/>{x}</p>)}</div></div>
  <div className="bottom-cta"><div><h2>Ready to inspect a dataset?</h2><p>One file is enough to start the current workflow.</p></div><Link className="button button-primary" to="/upload">Go to upload <ArrowRight size={16}/></Link></div>
</main></Shell>}

function Upload(){const [file,setFile]=useState<File|null>(null);const [drag,setDrag]=useState(false);const [job,setJob]=useState<Job|null>(null);const [error,setError]=useState('');const [busy,setBusy]=useState(false);const navigate=useNavigate();
  useEffect(()=>{if(!job||job.status==='completed'||job.status==='completed_with_warnings'||job.status==='failed')return;const timer=setInterval(async()=>{try{const next=await getJob(job.id);setJob(next);if(next.dashboard_ready){localStorage.setItem('incidentiq_dataset',next.id)} }catch(e){setError((e as Error).message)}},1400);return()=>clearInterval(timer)},[job?.id,job?.status,job?.dashboard_ready]);
  useEffect(()=>{if(job?.dashboard_ready){const t=setTimeout(()=>navigate(`/dashboard/${job.dataset_id||job.id}`),1000);return()=>clearTimeout(t)}},[job?.dashboard_ready]);
  const SUPPORTED_EXTENSIONS = [
  '.json',
  '.jsonl',
  '.ndjson',
  '.csv',
  '.tsv',
  '.xlsx',
  '.log',
  '.txt'
]

const choose = (f?: File) => {
  setError('')

  if (!f) return

  const extension = f.name
    .toLowerCase()
    .slice(f.name.lastIndexOf('.'))

  if (!SUPPORTED_EXTENSIONS.includes(extension)) {
    setError(
      'Unsupported file format. Please upload JSON, JSONL, CSV, TSV, XLSX, LOG or TXT.'
    )
    return
  }

  setFile(f)
  setJob(null)
}
  const submit=async()=>{if(!file)return;setBusy(true);setError('');try{const r=await uploadFile(file);setJob({id:r.job_id,filename:r.filename,status:'queued',stage:'queued',progress:0,message:'Upload received',dashboard_ready:false,report_ready:false})}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  const terminal=job&&['completed','completed_with_warnings','failed'].includes(job.status)
  return <Shell><main className="wrap page-main upload-page"><div className="page-heading compact"><Eyebrow>DATA INGESTION</Eyebrow><h1>Start an <em>investigation.</em></h1><p>Upload a JSON application log file. IncidentIQ will inspect its structure, normalize the records and prepare an evidence dashboard.</p></div>
  <div className="upload-layout"><section className="upload-panel"><div className="panel-heading"><div><span className="panel-kicker">NEW ANALYSIS</span><h2>Upload source data</h2></div><span className="format-badge"><FileJson size={14}/> Multiple formats</span></div>
    {!job?<><div className={`dropzone ${drag?'dragging':''}`} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);choose(e.dataTransfer.files[0])}}><div className="upload-icon"><UploadCloud size={25}/></div><h3>Drop your log file here</h3><p>or choose a file from your device</p><label className="button button-secondary">Browse files<input type="file" accept=".json,.jsonl,.ndjson,.csv,.tsv,.xlsx,.log,.txt" hidden onChange={e=>choose(e.target.files?.[0])}/></label><small>Single file · JSON, JSONL, CSV, TSV, XLSX, LOG or TXT · No database required</small></div>
      {file&&<div className="selected-file"><FileJson size={18}/><div><b>{file.name}</b><small>{(file.size/1024).toFixed(1)} KB · Ready to upload</small></div><button onClick={()=>setFile(null)} aria-label="Remove file"><X size={17}/></button></div>}
      {error&&<div className="error-inline"><CircleAlert size={15}/>{error}</div>}<button className="button button-primary submit-upload" disabled={!file||busy} onClick={submit}>{busy?<LoaderCircle className="spin" size={16}/>:<UploadCloud size={16}/>} Upload and analyze <ArrowRight size={16}/></button>
    </>:<div className="job-state"><div className="job-icon">{job.status==='failed'?<CircleAlert/>:job.dashboard_ready?<Check/>:<LoaderCircle className="spin"/>}</div><span className="panel-kicker">PROCESSING STATUS</span><h3>{job.filename}</h3><p>{job.message}</p><div className="progress-track"><span style={{width:`${job.progress}%`}}/></div><div className="progress-meta"><span>{job.stage.replaceAll('_',' ')}</span><b>{job.progress}%</b></div>{job.error&&<div className="error-inline">{job.error}</div>}{job.warning&&<div className="warning-inline">Dashboard is ready. AI report unavailable: {job.warning}</div>}{job.dashboard_ready&&<button className="button button-primary" onClick={()=>navigate(`/dashboard/${job.dataset_id||job.id}`)}>Open dashboard <ArrowRight size={16}/></button>}{job.status==='failed'&&<button className="button button-secondary" onClick={()=>{setJob(null);setFile(null)}}>Try another file</button>}</div>}
  </section><aside className="upload-aside"><div className="aside-card"><Eyebrow>WHAT HAPPENS NEXT</Eyebrow><div className="mini-step"><span>01</span><div><b>Field discovery</b><small>Inspect field names, types and samples.</small></div></div><div className="mini-step"><span>02</span><div><b>Schema mapping</b><small>Align source fields to the canonical schema.</small></div></div><div className="mini-step"><span>03</span><div><b>Python analysis</b><small>Calculate dashboard metrics and patterns.</small></div></div><div className="mini-step"><span>04</span><div><b>AI investigation</b><small>Generate an evidence-led technical report.</small></div></div></div><div className="aside-note"><ShieldCheck size={18}/><div><b>Evidence first</b><p>The dashboard is unlocked after normalization and Python analysis. The report becomes available when the AI investigation finishes.</p></div></div></aside></div>
  </main></Shell>}

function MetricCard({widget}:{widget:Widget}){return <article className="metric-card"><span>{widget.title}</span><strong>{typeof widget.value==='number'?widget.value.toLocaleString(undefined,{maximumFractionDigits:2}):widget.value}{widget.suffix}</strong><small>{widget.note}</small></article>}
const chartTooltip={contentStyle:{background:'#1b1c19',border:'1px solid #393a35',borderRadius:8,color:'#f1f0e9'},itemStyle:{color:'#e9e7df'},labelStyle:{color:'#aaa99f'}}
function ChartWidget({widget}:{widget:Widget}){const data=widget.data||[];const palette=['#c8a66a','#9b9b8e','#d16e52','#79917e','#b8b7ac','#8f7761'];return <article className="chart-card"><div className="chart-heading"><div><span className="panel-kicker">DATA BREAKDOWN</span><h3>{widget.title}</h3></div><span className="chart-menu">···</span></div><div className="chart-body">{widget.type==='donut'?<ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={data} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="82%" paddingAngle={3} stroke="none">{data.map((_,i)=><Cell key={i} fill={palette[i%palette.length]}/>)}</Pie><Tooltip {...chartTooltip}/><Legend verticalAlign="bottom" height={30} iconType="circle" wrapperStyle={{fontSize:11,color:'#aaa99f'}}/></PieChart></ResponsiveContainer>:<ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{top:8,right:12,left:-18,bottom:20}}><CartesianGrid stroke="#30312c" vertical={false}/><XAxis dataKey="name" tick={{fill:'#a4a399',fontSize:10}} axisLine={{stroke:'#44453e'}} tickLine={false} interval={0} angle={data.length>5?-18:0} textAnchor={data.length>5?'end':'middle'}/><YAxis tick={{fill:'#898980',fontSize:10}} axisLine={false} tickLine={false}/><Tooltip {...chartTooltip}/><Bar dataKey="value" fill="#b69a69" radius={[4,4,0,0]} maxBarSize={38}/></BarChart></ResponsiveContainer>}</div>{widget.suffix&&<small className="chart-footnote">Values shown in {widget.suffix}</small>}</article>}
function TableWidget({widget}:{widget:Widget}){return <article className="chart-card table-card"><div className="chart-heading"><div><span className="panel-kicker">TIME WINDOW SIGNALS</span><h3>{widget.title}</h3></div></div><div className="table-scroll"><table><thead><tr>{(widget.columns||[]).map(c=><th>{c.replaceAll('_',' ')}</th>)}</tr></thead><tbody>{(widget.data||[]).map((r,i)=><tr key={i}>{(widget.columns||[]).map(c=><td>{String(r[c]??'—').includes('T')?String(r[c]).replace('T',' ').slice(0,19):String(r[c]??'—')}</td>)}</tr>)}</tbody></table></div></article>}
function Dashboard(){const {id=''}=useParams();const [data,setData]=useState<DashboardData|null>(null);const [dataset,setDataset]=useState<any>(null);const [error,setError]=useState('');useEffect(()=>{Promise.all([getDashboard(id),getDataset(id)]).then(([d,s])=>{setData(d);setDataset(s)}).catch(e=>setError(e.message))},[id]);
  return <Shell><main className="wrap page-main"><div className="dashboard-top"><div><Eyebrow>OPERATIONS / DATASET</Eyebrow><h1>Analysis <em>overview.</em></h1><p>{dataset?.name||'Application log dataset'} · {dataset?.record_count??'—'} records</p></div><Link to="/upload" className="button button-secondary"><UploadCloud size={15}/> New analysis</Link></div>
    {error?<div className="empty-state"><CircleAlert/><h2>Dashboard unavailable</h2><p>{error}</p><Link to="/upload" className="button button-primary">Upload a dataset</Link></div>:!data?<div className="loading-state"><LoaderCircle className="spin"/> Preparing dashboard…</div>:<>
      <div className="dataset-meta"><span><i/> ANALYSIS READY</span><span>TIME RANGE · {data.dataset.time_range?.start?.slice(0,16)||'Not available'} — {data.dataset.time_range?.end?.slice(0,16)||'Not available'}</span><span>{Object.keys(data.dataset.services||{}).length} services detected</span></div>
      <div className="metrics-grid">{data.widgets.filter(w=>w.type==='metric').map(w=><MetricCard key={w.id} widget={w}/>)}</div>
      <div className="charts-grid">{data.widgets.filter(w=>w.type==='donut'||w.type==='bar').map(w=><ChartWidget key={w.id} widget={w}/>)}{data.widgets.filter(w=>w.type==='table').map(w=><TableWidget key={w.id} widget={w}/>)}</div>
      {!data.widgets.length&&<div className="empty-state"><BarChart3/><h2>No chartable signals found</h2><p>The file was processed, but the available fields did not produce dashboard widgets.</p></div>}
      <div className="dashboard-bottom"><div><Eyebrow>DATASET CONTEXT</Eyebrow><h3>Environment & service coverage</h3><div className="context-tags">{(data.dataset.environments||[]).map(x=><span>{x}</span>)}{(data.dataset.regions||[]).map(x=><span>{x}</span>)}{Object.keys(data.dataset.services||{}).map(x=><span>{x}</span>)}</div></div><div className="limitations"><CircleAlert size={17}/><div><b>Interpretation notes</b>{data.limitations.map(x=><p>{x}</p>)}</div></div></div>
      <div className="report-callout"><div><FileText size={20}/><div><b>Investigation report</b><p>Review root-cause hypotheses, evidence and recommended diagnostic steps.</p></div></div><Link to={`/report/${id}`} className="button button-primary">Open report <ArrowRight size={15}/></Link></div>
    </>}
  </main></Shell>}

function Report(){const {id=''}=useParams();const [report,setReport]=useState<string|null>(null);const [status,setStatus]=useState('loading');const [error,setError]=useState('');const [dataset,setDataset]=useState<any>(null);useEffect(()=>{getDataset(id).then(setDataset).catch(e=>setError(e.message));let alive=true;let timer:ReturnType<typeof setTimeout>;const load=async()=>{try{const r=await getReport(id);if(!alive)return;setStatus(r.status);setReport(r.report);setError(r.error||'');if(r.status==='processing')timer=setTimeout(load,2500)}catch(e){if(!alive)return;setStatus('failed');setError((e as Error).message)}};load();return()=>{alive=false;clearTimeout(timer)}},[id]);
  return <Shell><main className="wrap page-main report-page"><div className="dashboard-top"><div><Eyebrow>INVESTIGATION / REPORT</Eyebrow><h1>Technical <em>findings.</em></h1><p>{dataset?.name||'Application log dataset'} · AI-assisted investigation</p></div><Link to={`/dashboard/${id}`} className="button button-secondary"><BarChart3 size={15}/> Back to dashboard</Link></div>
    {status==='loading'||status==='processing'?<div className="loading-state"><LoaderCircle className="spin"/> {status==='processing'?'The investigation agent is reviewing evidence…':'Loading report…'}</div>:status==='failed'?<div className="empty-state"><CircleAlert/><h2>AI report unavailable</h2><p>{error||'The investigation could not be completed. Your Python dashboard remains available.'}</p><Link to={`/dashboard/${id}`} className="button button-primary">Return to dashboard</Link></div>:<article className="report-document"><div className="report-document-head"><div><span className="panel-kicker">INCIDENTIQ · INVESTIGATION OUTPUT</span><h2>Application incident investigation</h2><p>Generated from the uploaded dataset and Python-calculated evidence.</p></div><span className="report-ready"><i/> REPORT READY</span></div><div className="markdown-report"><ReactMarkdown>{report || ""}</ReactMarkdown></div><div className="report-disclaimer"><ShieldCheck size={17}/><span>AI-generated interpretation. Treat root-cause statements as hypotheses unless the report explicitly establishes direct verification.</span></div></article>}
  </main></Shell>}

export default function App(){return <Routes><Route path="/" element={<Home/>}/><Route path="/platform" element={<Platform/>}/><Route path="/upload" element={<Upload/>}/><Route path="/dashboard/:id" element={<Dashboard/>}/><Route path="/report/:id" element={<Report/>}/><Route path="*" element={<Home/>}/></Routes>}
