import React, { useState, useMemo, useEffect } from 'react'
import { complaints, cases, domains, stats, flagSets, catOf } from './data.js'

const USERS = [
  { email:'officer@demo.in', password:'demo1234', name:'R. Priya', role:'OFFICER' },
  { email:'admin@demo.in', password:'demo1234', name:'K. Anand', role:'ADMIN' }
]

const NAV = [
  ['inbox','Upload','\u2191'],
  ['complaints','Complaints','\u2630'],
  ['cases','Cases','\u25A4'],
  ['domains','Domains','\u25CE'],
  ['graph','Graph','\u2726'],
  ['notices','Notices','\u2709'],
  ['monitoring','Monitoring','\u25F0'],
  ['settings','Settings','\u2699']
]

function Chip({level}){
  const l = (level||'').toLowerCase()
  return <span className={'chip ' + l}>{level}</span>
}

function Header({user, theme, setTheme, onLogout}){
  return (
    <div className="hdr">
      <div className="logo">CP</div>
      <div className="brand">Cyber Patrolling Workbench</div>
      <div className="sep" />
      <div className="sub">Cyber Crime Wing · Local instance</div>
      <div className="hdr-right">
        <span className="demo-chip">DEMO DATA</span>
        <span className="model"><i className="dot" /> Local model {stats.model} · running</span>
        <span className="who">{user.name}</span>
        <span className="role-chip">{user.role}</span>
        <div className="theme-toggle">
          <button className={theme==='light'?'on':''} onClick={()=>setTheme('light')}>Light</button>
          <button className={theme==='dark'?'on':''} onClick={()=>setTheme('dark')}>Dark</button>
        </div>
        <button className="icon-btn" onClick={onLogout}>Sign out</button>
      </div>
    </div>
  )
}

function Login({onLogin}){
  const [email,setEmail]=useState('officer@demo.in')
  const [pw,setPw]=useState('demo1234')
  const [err,setErr]=useState('')
  function submit(e){
    e.preventDefault()
    const u = USERS.find(u => u.email===email.trim() && u.password===pw)
    if(!u){ setErr('Those details do not match an account on this machine.'); return }
    onLogin(u)
  }
  return (
    <div className="login">
      <form className="login-card" onSubmit={submit}>
        <h2>Cyber Patrolling Workbench</h2>
        <p>Cyber Crime Wing · local instance</p>
        {err && <div className="err">{err}</div>}
        <div className="field">
          <label>Username</label>
          <input value={email} onChange={e=>setEmail(e.target.value)} />
        </div>
        <div className="field">
          <label>Password</label>
          <input type="password" value={pw} onChange={e=>setPw(e.target.value)} />
        </div>
        <button className="btn primary" style={{width:'100%'}}>Sign in</button>
        <div className="hint">
          Officer: officer@demo.in / demo1234<br/>
          Admin: admin@demo.in / demo1234
        </div>
      </form>
    </div>
  )
}

function PageHead({title, sub, children}){
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </div>
  )
}

function Inbox(){
  const [parsed,setParsed]=useState(false)
  return (
    <>
      <PageHead title="Upload" sub="One complaint workbook for the day. The officer confirms what gets parsed.">
        <button className="btn">Choose file</button>
        <button className="btn primary" onClick={()=>setParsed(true)}>Parse</button>
      </PageHead>
      <div className="card">
        <div className="card-head">SOURCE FILE<div className="right">ncrp_daily_2026-12-24.xlsx</div></div>
        <div style={{padding:14}}>
          <dl className="kv">
            <dt>Detected type</dt><dd>XLSX · sheet 1 of 1 · 40 data rows</dd>
            <dt>Crime Additional Information</dt><dd>mapped to column F</dd>
            <dt>Suspect details</dt><dd>mapped to column G</dd>
            <dt>SHA-256</dt><dd className="mono">9f2c41a7be03d85c1e6b47f0a9d2c853b7e10fa6d4c29b8e7f3016a5d9c4b2e8</dd>
            <dt>Status</dt><dd>{parsed ? <span className="chip green">Parsed</span> : <span className="chip">Awaiting parse</span>}</dd>
          </dl>
        </div>
      </div>
      {parsed && (
        <div className="card">
          <div className="card-head">IMPORT SUMMARY</div>
          <table>
            <thead><tr><th>Rows read</th><th>Rejected</th><th>Indicators extracted</th><th>Warnings</th></tr></thead>
            <tbody><tr><td>40</td><td>1 · missing complaint ID</td><td>146</td><td>2 · district name not recognised</td></tr></tbody>
          </table>
        </div>
      )}
    </>
  )
}

function Complaints(){
  const [open,setOpen]=useState(null)
  const c = open!=null ? complaints[open] : null
  return (
    <>
      <PageHead title="Complaints" sub="The day's complaints with the indicators pulled out of each one." />
      <div className="card">
        <table>
          <thead><tr><th>Complaint</th><th>District</th><th>Received</th><th>Crime Additional Information</th><th>Indicators</th><th>Status</th></tr></thead>
          <tbody>
            {complaints.slice(0,14).map((x,i)=>(
              <tr key={x.id} onClick={()=>setOpen(i)}>
                <td className="mono">{x.id}</td>
                <td>{x.district}</td>
                <td className="dim">{x.date}</td>
                <td className="dim" style={{maxWidth:420}}>{x.text.slice(0,110)}…</td>
                <td>{x.indicators}</td>
                <td><span className="chip">{x.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{padding:'8px 14px',color:'var(--fg3)',fontSize:11}}>Showing 14 of 40</div>
      </div>
      {c && (
        <div className="card">
          <div className="card-head">{c.id}<div className="right">{c.district} · {c.date}</div></div>
          <div style={{padding:14}}>
            <div className="dim" style={{marginBottom:10}}>{c.text}</div>
            <div className="pills">
              <span className="pill">{c.domain}</span>
              <span className="pill">vidyasri.pay@okhdfcbank</span>
              <span className="pill">+91 98400 12345</span>
              <span className="pill">@tn_eb_refund</span>
              <span className="pill">tnebpay@ybl</span>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

function Cases(){
  const [sel,setSel]=useState(cases[0].id)
  const c = cases.find(x=>x.id===sel)
  return (
    <>
      <PageHead title="Cases" sub="Complaints that share a payment identifier or the same infrastructure, grouped into one case.">
        <button className="btn">Export CSV</button>
        <button className="btn primary">Open case</button>
      </PageHead>
      <div className="card">
        <table>
          <thead><tr><th>Case</th><th>Shared key</th><th>Complaints</th><th>Combined indicators</th><th>Risk level</th><th>Last complaint</th></tr></thead>
          <tbody>
            {cases.map(x=>(
              <tr key={x.id} onClick={()=>setSel(x.id)} style={sel===x.id?{background:'var(--bg3)'}:{}}>
                <td className="mono">{x.id}</td>
                <td><strong>{x.key}</strong> <span className="muted">· {x.type}</span></td>
                <td>{x.complaints}</td>
                <td>{x.indicators}</td>
                <td><Chip level={x.level} /></td>
                <td className="dim">{x.last}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card">
        <div className="card-head">{c.id} · {c.complaints} COMPLAINTS GROUPED UNDER ONE {c.type.toUpperCase()}
          <div className="right">Opened 24 Dec 2026, 18:12 IST</div></div>
        <div style={{padding:14,display:'flex',gap:30,flexWrap:'wrap'}}>
          <div>
            <div style={{fontSize:10,letterSpacing:'.07em',color:'var(--fg3)'}}>SHARED KEY</div>
            <div style={{fontWeight:600,marginTop:3}}>{c.key}</div>
            <div className="muted small">{c.type} · {c.note}</div>
          </div>
          <div>
            <div style={{fontSize:10,letterSpacing:'.07em',color:'var(--fg3)'}}>COMBINED INDICATORS</div>
            <div style={{marginTop:3}}>{c.indicators} indicators across {c.domains.length} domains</div>
          </div>
          <div>
            <div style={{fontSize:10,letterSpacing:'.07em',color:'var(--fg3)'}}>RISK LEVEL</div>
            <div style={{marginTop:4}}><Chip level={c.level} /> <span className="muted small">AI recommendation</span></div>
          </div>
          <div style={{marginLeft:'auto',display:'flex',gap:8,alignItems:'flex-start'}}>
            <button className="btn sm">Accept</button><button className="btn sm">Reject</button>
          </div>
        </div>
        <table>
          <thead><tr><th>Complaint</th><th>District</th><th>Received</th><th>Crime Additional Information</th><th>Indicators</th><th>Status</th></tr></thead>
          <tbody>
            {complaints.filter(x=>c.domains.includes(x.domain)).slice(0,4).map(x=>(
              <tr key={x.id}>
                <td className="mono">{x.id}</td><td>{x.district}</td><td className="dim">{x.date}</td>
                <td className="dim" style={{maxWidth:360}}>{x.text.slice(0,95)}…</td>
                <td>{x.indicators}</td><td><span className="chip">{x.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function Domains({onOpen}){
  return (
    <>
      <PageHead title="Domains" sub="Every domain extracted from the complaints, with its label and current risk." />
      <div className="card">
        <table>
          <thead><tr><th>Domain</th><th>Status label</th><th>Registered</th><th>Hosting</th><th>Risk</th><th>Red flags</th></tr></thead>
          <tbody>
            {domains.map(d=>(
              <tr key={d.domain} onClick={()=>onOpen(d.domain)}>
                <td className="mono">{d.domain}</td>
                <td><span className="chip">{d.status}</span></td>
                <td className="dim">{d.reg}</td>
                <td className="dim">{d.hosting}</td>
                <td><Chip level={d.risk} /></td>
                <td>{d.firedCount} of {d.applicable}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function DomainDetail({name, onBack}){
  const d = domains.find(x=>x.domain===name) || domains[0]
  const groups = [
    ['Domain & infrastructure', d.flags.filter(f=>f.cat==='domain')],
    ['Website content', d.flags.filter(f=>f.cat==='content')],
    ['Payment', d.flags.filter(f=>f.cat==='payment')],
    ['Intelligence correlation', d.flags.filter(f=>f.cat==='intel')]
  ]
  const fired = d.flags.filter(f=>f.fired)
  return (
    <>
      <PageHead title={d.domain} sub={`First seen ${d.reg} · last seen 2026-12-24 · CASE-2026-0142`}>
        <button className="btn" onClick={onBack}>Back</button>
        <button className="btn primary">Verify classification</button>
      </PageHead>
      <div className="two">
        <div>
          <div className="card">
            <div className="card-head">EVIDENCE CAPTURE · 24 DEC 2026, 18:42 IST<div className="right">GET and render only · no form filled, no payment made</div></div>
            <div style={{padding:14,display:'grid',gridTemplateColumns:'190px 1fr',gap:18}}>
              <div style={{border:'1px solid var(--line)',borderRadius:5,height:130,background:'var(--bg2)',
                display:'grid',placeItems:'center',color:'var(--fg3)',fontSize:11,textAlign:'center',padding:10}}>
                Screenshot<br/>{d.domain}<br/><span className="mono" style={{fontSize:9}}>sha256 9f2c…b2e8</span>
              </div>
              <dl className="kv">
                <dt>Requested URL</dt><dd className="mono">http://{d.domain}/pay</dd>
                <dt>Final URL</dt><dd className="mono">https://{d.domain}/pay/step2</dd>
                <dt>HTTP status</dt><dd>200 · 1 redirect</dd>
                <dt>Page title</dt><dd>Online Bill Payment</dd>
                <dt>Payment page</dt><dd>yes</dd>
                <dt>Login page</dt><dd>no</dd>
              </dl>
            </div>
          </div>
          <div className="card">
            <div className="card-head">PAYMENT INTELLIGENCE · FROM PUBLIC PAGE CONTENT ONLY<div className="right">Passive inspection</div></div>
            <div style={{padding:14}}>
              <div className="pills" style={{marginBottom:12}}>
                {d.payModes.map(m=><span key={m} className="pill">{m}</span>)}
              </div>
              <dl className="kv">
                <dt>Gateway</dt><dd>Not identified</dd>
                <dt>Beneficiary visible</dt><dd>No</dd>
                <dt>Anonymous payment</dt><dd>Yes</dd>
                <dt>Suspicious payment</dt><dd>Yes</dd>
                <dt>Unauthorised gateway</dt><dd>Requires verification</dd>
                <dt>Action recommended</dt><dd>Notice</dd>
              </dl>
            </div>
          </div>
          <div className="card">
            <div className="card-head">RED FLAGS · {d.firedCount} FIRED OF {d.applicable} APPLICABLE<div className="right">Weights editable in Settings</div></div>
            <div style={{padding:'6px 14px 14px'}}>
              {groups.map(([title,flags])=>(
                <div key={title} style={{marginTop:10}}>
                  <div style={{fontSize:10,letterSpacing:'.07em',color:'var(--fg3)',marginBottom:4}}>{title.toUpperCase()}</div>
                  {flags.map(f=>(
                    <div key={f.label} className={'flag' + (f.fired?' on':'')}>
                      <span className="box">{f.fired?'✓':''}</span>
                      <span style={{opacity:f.fired?1:.55}}>{f.label}</span>
                      <span className="w">weight {f.weight}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
        <div>
          <div className="card" style={{position:'sticky',top:0}}>
            <div className="card-head">WHY THIS SCORE<div className="right">AI recommendation</div></div>
            <div style={{padding:14}}>
              <div className="stat">{d.pct}%</div>
              <div className="bar"><span style={{width:d.pct+'%'}} /></div>
              <div className="row-flex" style={{gap:6,marginTop:6}}>
                <span className="chip low" style={{opacity:d.risk==='LOW'?1:.4}}>Low</span>
                <span className="chip medium" style={{opacity:d.risk==='MEDIUM'?1:.4}}>Medium</span>
                <span className="chip high" style={{opacity:d.risk==='HIGH'?1:.4}}>High</span>
                <span className="chip critical" style={{opacity:d.risk==='CRITICAL'?1:.4}}>Critical</span>
              </div>
              <dl className="kv" style={{marginTop:14}}>
                <dt>Red flags fired</dt><dd>{d.firedCount}</dd>
                <dt>Applicable criteria</dt><dd>{d.applicable}</dd>
                <dt>Risk level</dt><dd><Chip level={d.risk} /></dd>
              </dl>
              <div style={{marginTop:14,borderTop:'1px solid var(--line)',paddingTop:10}}>
                {fired.slice(0,6).map(f=>(
                  <div className="flag" key={f.label}>
                    <span className="box" style={{background:'var(--fg)',borderColor:'var(--fg)',color:'var(--bg)'}}>✓</span>
                    <span>{f.label}<div className="flag-note">seen on the captured page</div></span>
                    <span className="w">+{f.weight}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="card">
            <div className="card-head">CLASSIFICATION</div>
            <div style={{padding:14}}>
              <div>Fake government website <span className="muted small">· confidence 0.86</span></div>
              <div style={{marginTop:4}}>Fake electricity bill payment <span className="muted small">· confidence 0.72</span></div>
              <div className="row-flex" style={{marginTop:12,gap:8}}>
                <button className="btn sm">Accept</button>
                <button className="btn sm">Modify</button>
                <button className="btn sm">Reject</button>
              </div>
              <div className="hint" style={{borderTop:'1px solid var(--line)'}}>
                Category is final only after human verification, and a notice cannot be generated before that.
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}

function Graph(){
  const nodes = [
    {id:'NCRP 08841', x:60, y:120, t:'complaint'},
    {id:'tneb-onlinebillpay.in', x:210, y:100, t:'domain'},
    {id:'103.87.42.19', x:210, y:200, t:'ip'},
    {id:'vidyasri.pay@okhdfcbank', x:60, y:230, t:'pay'},
    {id:'ebbill-tn-online.in', x:210, y:300, t:'domain'},
    {id:'tgnov-eb-pay.in', x:390, y:150, t:'domain'},
    {id:'NCRP 09012', x:60, y:330, t:'complaint'},
    {id:'tnebpay@ybl', x:390, y:300, t:'pay'},
    {id:'NCRP 09177', x:520, y:240, t:'complaint'},
    {id:'pmkisan-refund-claim.in', x:520, y:70, t:'domain'}
  ]
  const edges = [
    [0,1],[1,2],[2,4],[3,1],[3,4],[1,5],[4,5],[5,7],[6,4],[7,8],[5,9]
  ]
  const color = t => t==='domain' ? 'var(--fg)' : t==='ip' ? 'var(--fg2)' : t==='pay' ? 'var(--amber)' : 'var(--fg3)'
  return (
    <>
      <PageHead title="Graph" sub="Domains, IPs, payment identifiers and complaints, linked by shared hosting, nameserver, redirect and payment use.">
        <button className="btn">Domains 5</button><button className="btn">IPs 1</button>
        <button className="btn">Payment identifiers 2</button><button className="btn">Complaints 3</button>
      </PageHead>
      <div className="two">
        <div className="graph-wrap">
          <svg viewBox="0 0 620 400" style={{width:'100%',height:420,display:'block'}}>
            {edges.map(([a,b],i)=>{
              const A=nodes[a],B=nodes[b]
              return <line key={i} x1={A.x} y1={A.y} x2={B.x} y2={B.y} stroke="var(--line)" strokeWidth="1.4" />
            })}
            {nodes.map((n,i)=>(
              <g key={i}>
                <circle cx={n.x} cy={n.y} r={n.t==='complaint'?6:8}
                  fill={n.t==='complaint'?color(n.t):'var(--bg)'} stroke={color(n.t)} strokeWidth="1.6" />
                <text x={n.x} y={n.y-14} fontSize="9.5" textAnchor="middle" fill="var(--fg2)">{n.id}</text>
              </g>
            ))}
          </svg>
          <div className="legend">
            <span><i style={{background:'var(--fg)'}} />Domain</span>
            <span><i style={{background:'var(--fg2)'}} />IP</span>
            <span><i style={{background:'var(--amber)'}} />Payment identifier</span>
            <span><i style={{background:'var(--fg3)'}} />Complaint</span>
            <span style={{marginLeft:'auto'}}>Solid line: shared hosting or payment use</span>
          </div>
        </div>
        <div>
          <div className="card">
            <div className="card-head">CLUSTER C-07<div className="right">AI recommendation</div></div>
            <div style={{padding:14}}>
              <div className="row-flex"><Chip level="HIGH" /><span className="muted small">risk 70%</span></div>
              <dl className="kv" style={{marginTop:12}}>
                <dt>Domains</dt><dd>3</dd>
                <dt>IP addresses</dt><dd>1 · 103.87.42.19</dd>
                <dt>Nameserver</dt><dd>ns1.hostbase.co</dd>
                <dt>Payment identifiers</dt><dd>2 UPI IDs</dd>
                <dt>Complaints</dt><dd>3 · 3 districts</dd>
                <dt>Case</dt><dd className="mono">CASE-2026-0142</dd>
              </dl>
              <button className="btn primary" style={{width:'100%',marginTop:12}}>Open case</button>
            </div>
          </div>
          <div className="card">
            <div className="card-head">MEMBERS<div className="right">by node</div></div>
            <table>
              <tbody>
                {['tneb-onlinebillpay.in','tgnov-eb-pay.in','ebbill-tn-online.in','103.87.42.19','vidyasri.pay@okhdfcbank','tnebpay@ybl','NCRP/2026/2412/08841','NCRP/2026/2412/09012','NCRP/2026/2412/09177'].map((m,i)=>(
                  <tr key={m}><td className="mono small">{m}</td><td className="muted small" style={{textAlign:'right'}}>{i<3?'domain':i===3?'IP':i<6?'UPI ID':'complaint'}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  )
}

function Notices(){
  const verified = domains.filter(d=>d.status!=='New')
  return (
    <>
      <PageHead title="Notices" sub="Section 79(3)(b) drafts, generated only from a verified category and its evidence pack." />
      <div className="card">
        <table>
          <thead><tr><th>Domain</th><th>Verified category</th><th>Evidence</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {domains.map(d=>{
              const ok = d.status==='Previously Reported' || d.status==='Blacklisted'
              return (
                <tr key={d.domain}>
                  <td className="mono">{d.domain}</td>
                  <td>{ok ? 'Fake government website' : <span className="muted">Not verified</span>}</td>
                  <td>{ok ? '4 files · 2 hashes' : '—'}</td>
                  <td>{ok ? <span className="chip green">Ready</span> : <span className="chip">Blocked</span>}</td>
                  <td style={{textAlign:'right'}}>
                    <button className="btn sm" disabled={!ok}>Preview</button>{' '}
                    <button className="btn sm" disabled={!ok}>DOCX</button>{' '}
                    <button className="btn sm" disabled={!ok}>PDF</button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="card">
        <div className="card-head">PREVIEW · tneb-onlinebillpay.in</div>
        <div style={{padding:18,fontSize:12.5,lineHeight:1.7}}>
          <div style={{fontWeight:600,marginBottom:8}}>Draft notice under Section 79(3)(b), Information Technology Act</div>
          <div className="dim">
            To the Designated Officer, {domains[0].domain}. This office has verified that the URL
            https://tneb-onlinebillpay.in/pay/step2 is being used to impersonate a government utility payment
            portal and to collect payments to a personal UPI identifier. A capture of the page, its final URL,
            the access timestamp and the SHA-256 of the stored evidence accompany this notice.
            You are requested to disable access to the said URL. Category: fake government website.
            Verified by the investigating officer on 24 December 2026.
          </div>
        </div>
      </div>
    </>
  )
}

function Monitoring(){
  return (
    <>
      <PageHead title="Monitoring" sub="Watched domains, with the last check, the next check and what changed.">
        <button className="btn">Export CSV</button>
        <button className="btn primary">Re-check all</button>
      </PageHead>
      <div className="card">
        <table>
          <thead><tr><th>Domain</th><th>Last check</th><th>Next check</th><th>Changed fields</th><th>Alert</th></tr></thead>
          <tbody>
            {domains.slice(0,5).map((d,i)=>(
              <tr key={d.domain}>
                <td className="mono">{d.domain}</td>
                <td className="dim">2026-12-24 06:00</td>
                <td className="dim">2026-12-25 06:00</td>
                <td>{i===0 ? 'Resolved IP, certificate' : i===2 ? 'Payment identifier' : <span className="muted">none</span>}</td>
                <td>{i===0 || i===2 ? <span className="chip high">Alert</span> : <span className="muted">—</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card">
        <div className="card-head">ALERTS</div>
        <table>
          <thead><tr><th>Domain</th><th>Field</th><th>Was</th><th>Now</th><th>At</th></tr></thead>
          <tbody>
            <tr><td className="mono">tneb-onlinebillpay.in</td><td>Resolved IP</td><td className="mono">103.87.42.19</td><td className="mono">185.42.9.77</td><td className="dim">2026-12-24 06:00</td></tr>
            <tr><td className="mono">ebbill-tn-online.in</td><td>Payment identifier</td><td className="mono">tnebpay@ybl</td><td className="mono">ebpay@axl</td><td className="dim">2026-12-24 06:00</td></tr>
          </tbody>
        </table>
      </div>
    </>
  )
}

function Settings({role}){
  if(role!=='ADMIN'){
    return (<><PageHead title="Settings" sub="Admin only." /><div className="card"><div className="empty">The officer account cannot open Settings. This is enforced in the backend.</div></div></>)
  }
  return (
    <>
      <PageHead title="Settings" sub="Weights, risk bands and sources. Everything here is data, not code.">
        <button className="btn primary">Save</button>
      </PageHead>
      <div className="card">
        <div className="card-head">FLAG WEIGHTS</div>
        <table>
          <thead><tr><th>Category</th><th>Default weight</th><th>Editable</th></tr></thead>
          <tbody>
            <tr><td>Domain &amp; infrastructure</td><td>8</td><td>yes</td></tr>
            <tr><td>Website content</td><td>5</td><td>yes</td></tr>
            <tr><td>Payment</td><td>7</td><td>yes</td></tr>
            <tr><td>Intelligence correlation</td><td>6</td><td>yes</td></tr>
          </tbody>
        </table>
      </div>
      <div className="card">
        <div className="card-head">RISK BANDS</div>
        <table>
          <thead><tr><th>Band</th><th>From</th><th>To</th></tr></thead>
          <tbody>
            <tr><td><span className="chip low">Low</span></td><td>0</td><td>30</td></tr>
            <tr><td><span className="chip medium">Medium</span></td><td>30</td><td>55</td></tr>
            <tr><td><span className="chip high">High</span></td><td>55</td><td>80</td></tr>
            <tr><td><span className="chip critical">Critical</span></td><td>80</td><td>100</td></tr>
          </tbody>
        </table>
      </div>
      <div className="card">
        <div className="card-head">BLACKLIST SOURCES</div>
        <table>
          <thead><tr><th>Source</th><th>Type</th><th>Last synced</th></tr></thead>
          <tbody>
            <tr><td>Internal NCRP history</td><td>Internal</td><td className="dim">2026-12-24 06:00</td></tr>
            <tr><td>Cyber Crime Wing blocklist</td><td>Authorised</td><td className="dim">2026-12-24 06:00</td></tr>
            <tr><td>Local threat feed (demo)</td><td>Authorised</td><td className="dim">2026-12-23 18:00</td></tr>
          </tbody>
        </table>
      </div>
    </>
  )
}

function Audit(){
  const rows = [
    ['2026-12-24 18:12','R. Priya','Opened case','CASE-2026-0142'],
    ['2026-12-24 18:14','R. Priya','Parsed file','ncrp_daily_2026-12-24.xlsx'],
    ['2026-12-24 18:42','system','Captured evidence','tneb-onlinebillpay.in'],
    ['2026-12-24 18:44','system','Scored domain','tneb-onlinebillpay.in · 70%'],
    ['2026-12-24 18:51','R. Priya','Verified classification','Fake government website'],
    ['2026-12-24 18:53','R. Priya','Generated notice','tneb-onlinebillpay.in · DOCX, PDF'],
    ['2026-12-24 19:02','K. Anand','Edited weights','payment 7 → 8'],
    ['2026-12-24 19:03','K. Anand','Blocked action','attempted to open case · 403']
  ]
  return (
    <>
      <PageHead title="Audit log" sub="Append only. No role can edit or delete an entry.">
        <button className="btn">Export CSV</button>
      </PageHead>
      <div className="card">
        <table>
          <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th></tr></thead>
          <tbody>{rows.map((r,i)=><tr key={i}><td className="dim">{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td className="mono small">{r[3]}</td></tr>)}</tbody>
        </table>
      </div>
    </>
  )
}

export default function App(){
  const [user,setUser]=useState(null)
  const [route,setRoute]=useState('cases')
  const [domain,setDomain]=useState(null)
  const [theme,setTheme]=useState(() => localStorage.getItem('cpw-theme') || 'light')

  useEffect(()=>{ localStorage.setItem('cpw-theme', theme); document.documentElement.setAttribute('data-theme', theme) },[theme])

  if(!user) return (
    <div data-theme={theme} style={{height:'100%'}}>
      <Login onLogin={(u)=>{ setUser(u); setRoute(u.role==='ADMIN'?'settings':'cases') }} />
    </div>
  )

  const admin = user.role==='ADMIN'
  const blocked = admin && ['inbox','complaints','cases','domains','graph','notices','monitoring'].includes(route)

  let body
  if(blocked) body = (<><PageHead title="Not available to this role" sub="The administrator cannot open case data. This is enforced in the backend." /><div className="card"><div className="empty">403 · blocked for the admin role</div></div></>)
  else if(domain) body = <DomainDetail name={domain} onBack={()=>setDomain(null)} />
  else if(route==='inbox') body = <Inbox />
  else if(route==='complaints') body = <Complaints />
  else if(route==='cases') body = <Cases />
  else if(route==='domains') body = <Domains onOpen={(d)=>setDomain(d)} />
  else if(route==='graph') body = <Graph />
  else if(route==='notices') body = <Notices />
  else if(route==='monitoring') body = <Monitoring />
  else if(route==='settings') body = <Settings role={user.role} />
  else body = <Audit />

  return (
    <div className="app" data-theme={theme}>
      <Header user={user} theme={theme} setTheme={setTheme} onLogout={()=>{ setUser(null); setDomain(null) }} />
      <div className="notice">
        <span className="notice-tag">NOTICE</span>
        <span>Decision-support only. AI outputs are recommendations and need human verification.</span>
      </div>
      <div className="body">
        <div className="side">
          <div className="side-label">WORKSPACE</div>
          <div className="nav">
            {NAV.map(([k,label,g])=>(
              <button key={k} className={route===k && !domain ? 'on':''}
                onClick={()=>{ setDomain(null); setRoute(k) }}>
                <span className="glyph">{g}</span>{label}
              </button>
            ))}
            <button className={route==='audit'?'on':''} onClick={()=>{ setDomain(null); setRoute('audit') }}>
              <span className="glyph">▦</span>Audit log
            </button>
          </div>
          <div className="side-foot">Local only · no external requests<br/>Audit log · append-only</div>
        </div>
        <div className="main">{body}</div>
      </div>
    </div>
  )
}
