// Seeded demo data. Everything here is synthetic.

const districts = ['Chennai','Coimbatore','Madurai','Tiruchirappalli','Salem','Tirunelveli','Erode','Vellore']
const cats = ['Online financial fraud','Fake website','UPI fraud','Social media impersonation','Fake job offer','Loan app fraud']
const doms = [
  {domain:'tneb-onlinebillpay.in', status:'Previously Reported', reg:'2026-12-11', ip:'103.87.42.19', ns:'ns1.hostbase.co', asn:'AS135721', hosting:'HostBase Cloud', cert:'R3 / Let\'s Encrypt', risk:'HIGH', pct:70},
  {domain:'tgnov-eb-pay.in', status:'Previously Reported', reg:'2026-12-09', ip:'103.87.42.19', ns:'ns1.hostbase.co', asn:'AS135721', hosting:'HostBase Cloud', cert:'R3 / Let\'s Encrypt', risk:'HIGH', pct:74},
  {domain:'ebbill-tn-online.in', status:'New', reg:'2026-12-08', ip:'103.87.42.19', ns:'ns2.regdns.net', asn:'AS135721', hosting:'HostBase Cloud', cert:'R10 / Let\'s Encrypt', risk:'CRITICAL', pct:88},
  {domain:'quickloan-apply.in', status:'Blacklisted', reg:'2026-11-02', ip:'45.118.7.203', ns:'ns1.dnspark.net', asn:'AS45012', hosting:'Skyline Hosting', cert:'E1 / Let\'s Encrypt', risk:'CRITICAL', pct:91},
  {domain:'pmkisan-refund-claim.in', status:'New', reg:'2026-12-18', ip:'185.42.9.77', ns:'ns1.hostbase.co', asn:'AS204188', hosting:'Orbit Servers', cert:'R3 / Let\'s Encrypt', risk:'HIGH', pct:66},
  {domain:'pmkisan-samman-yojna.in', status:'Under Monitoring', reg:'2026-12-16', ip:'185.42.9.77', ns:'ns1.hostbase.co', asn:'AS204188', hosting:'Orbit Servers', cert:'R3 / Let\'s Encrypt', risk:'MEDIUM', pct:52}
]
const payModes = ['UPI','UPI QR','Bank transfer','Payment link','Card','Net banking','Wallet','Crypto','Gift card']
const flagSets = {
  domain:['Domain recently registered','Registration information privacy protected','Changing infrastructure','Hosting or IP linked to malicious infrastructure','Shared suspicious infrastructure','Look-alike domain','Blacklist match','Suspicious SSL certificate','Frequent DNS or IP changes'],
  content:['False claims','Fake government or financial identity','Unrealistic offers or returns','Urgent payment demand','Requests for sensitive information','Fake support contact','Fake login or credential page','Inconsistent branding','Suspicious redirect','Newly registered high-risk site','Matches a previously reported site'],
  payment:['Anonymous transfer','Personal account for a business claim','Unrelated beneficiary','Suspicious gateway','Unauthorised gateway','Payment page on another domain','Crypto only','Gift card','Suspicious QR','Multiple payment identifiers'],
  intel:['Previous NCRP complaints','Internal reports','Prior takedown action','Blacklisted association','Shared malicious infrastructure','Similar previously classified site','Repeated payment identifiers']
}
const catOf = f => flagSets.domain.includes(f)?'domain':flagSets.content.includes(f)?'content':flagSets.payment.includes(f)?'payment':'intel'

const domainFlags = {
  'tneb-onlinebillpay.in':['Domain recently registered','Registration information privacy protected','Look-alike domain','Changing infrastructure','Suspicious SSL certificate','Shared suspicious infrastructure','Fake government or financial identity','False claims','Unrealistic offers or returns','Inconsistent branding','Suspicious redirect','Newly registered high-risk site','Matches a previously reported site','Urgent payment demand','Fake login or credential page','Personal account for a business claim','Anonymous transfer','Suspicious gateway','QR code with unknown beneficiary','Previous NCRP complaints','Internal reports','Repeated payment identifiers'],
  'tgnov-eb-pay.in':['Domain recently registered','Look-alike domain','Changing infrastructure','Fake government or financial identity','False claims','Urgent payment demand','Inconsistent branding','Personal account for a business claim','Anonymous transfer','Suspicious gateway','Previous NCRP complaints','Repeated payment identifiers'],
  'ebbill-tn-online.in':['Domain recently registered','Registration information privacy protected','Look-alike domain','Hosting or IP linked to malicious infrastructure','Shared suspicious infrastructure','Suspicious SSL certificate','Fake government or financial identity','Fake login or credential page','Requests for sensitive information','False claims','Urgent payment demand','Newly registered high-risk site','Anonymous transfer','Personal account for a business claim','Crypto only','Suspicious QR','Previous NCRP complaints','Shared malicious infrastructure','Prior takedown action','Repeated payment identifiers'],
  'quickloan-apply.in':['Domain recently registered','Blacklist match','Changing infrastructure','Fake government or financial identity','Urgent payment demand','Requests for sensitive information','Personal account for a business claim','Unauthorised gateway','Crypto only','Gift card','Prior takedown action','Blacklisted association'],
  'pmkisan-refund-claim.in':['Domain recently registered','Look-alike domain','Fake government or financial identity','Urgent payment demand','Anonymous transfer','Suspicious QR'],
  'pmkisan-samman-yojna.in':['Domain recently registered','Fake government or financial identity','Urgent payment demand','Anonymous transfer']
}

const texts = [
  'Paid Rs 48,000 to UPI ID vidyasri.pay@okhdfcbank after a bill update message sent the link tneb-onlinebillpay.in. No receipt, number switched off.',
  'Site asked for Rs 12,500 to the same UPI QR for a subsidy claim; no receipt issued, number switched off',
  'Same UPI ID shown on tgnov-eb-pay.in; complainant sent a screenshot of the payment page',
  'Clicked a link on WhatsApp from an unknown number, entered card details on ebbill-tn-online.in, Rs 22,400 debited in three transactions',
  'Loan app quickloan-apply.in took documents and then demanded Rs 9,000 as processing fee to the UPI ID given on the page',
  'Received a message saying PM Kisan refund is pending, link took me to pmkisan-refund-claim.in and asked for Aadhaar and bank details',
  'Instagram page posing as electricity board customer care, gave a Telegram channel for support, then asked for a QR payment of Rs 6,800',
  'Fake job offer on Telegram, asked to pay a registration fee to tnebpay@ybl for a data entry job',
  'Domain tneb-onlinebillpay.in opened a login box that looked exactly like the TNEB portal',
  'Was told my connection would be cut in 24 hours, paid Rs 3,200 on the link sent by SMS',
  'Complainant states the site showed a countdown timer and demanded immediate payment',
  'Bank statement shows three transfers to the same UPI ID within four minutes of each other'
]

function mkComplaints(n){
  const out=[]
  for(let i=0;i<n;i++){
    const d = doms[i % doms.length]
    const t = texts[i % texts.length]
    out.push({
      id:'NCRP/2026/2412/' + String(88000 + i*17),
      date:'2026-12-' + String(10 + (i % 15)).padStart(2,'0'),
      district:districts[i % districts.length],
      category:cats[i % cats.length],
      text:t + (i >= texts.length ? ' (complaint ' + (i+1) + ')' : ''),
      suspect:'Mobile +91 98400 1' + String(2300 + i).slice(0,4) + ' / account holder not verified',
      domain:d.domain,
      status: i % 5 === 0 ? 'Previously Reported' : (i % 7 === 0 ? 'Blacklisted' : 'New'),
      indicators: 2 + (i % 5)
    })
  }
  return out
}

export const complaints = mkComplaints(40)

export const cases = [
  {id:'CASE-2026-0142', key:'vidyasri.pay@okhdfcbank', type:'UPI ID', level:'HIGH', complaints:3, indicators:9, last:'2026-12-24', domains:['tneb-onlinebillpay.in','tgnov-eb-pay.in','ebbill-tn-online.in'], note:'3 complaints · 3 districts'},
  {id:'CASE-2026-0139', key:'quickloan-apply.in', type:'Domain', level:'CRITICAL', complaints:2, indicators:7, last:'2026-12-24', domains:['quickloan-apply.in'], note:'2 complaints · 2 districts'},
  {id:'CASE-2026-0131', key:'45.118.7.203', type:'Resolved IP', level:'CRITICAL', complaints:4, indicators:11, last:'2026-12-23', domains:['quickloan-apply.in'], note:'4 complaints · 3 districts'},
  {id:'CASE-2026-0128', key:'@tn_eb_refund', type:'Telegram', level:'MEDIUM', complaints:2, indicators:5, last:'2026-12-23', domains:['pmkisan-refund-claim.in'], note:'2 complaints · 1 district'},
  {id:'CASE-2026-0125', key:'+91 98400 12345', type:'Phone', level:'MEDIUM', complaints:3, indicators:6, last:'2026-12-22', domains:['pmkisan-samman-yojna.in'], note:'3 complaints · 2 districts'},
  {id:'CASE-2026-0119', key:'ns1.hostbase.co', type:'Nameserver', level:'LOW', complaints:2, indicators:4, last:'2026-12-21', domains:['pmkisan-samman-yojna.in'], note:'2 complaints · 1 district'}
]

export const domains = doms.map(d => {
  const fired = domainFlags[d.domain] || []
  const all = Object.values(flagSets).flat()
  const flags = all.map(label => ({
    label, cat:catOf(label), fired:fired.includes(label),
    weight: (catOf(label)==='payment'?7:catOf(label)==='domain'?8:catOf(label)==='content'?5:6)
  }))
  const applicable = flags.length
  const firedW = flags.filter(f=>f.fired).reduce((s,f)=>s+f.weight,0)
  const appW = flags.reduce((s,f)=>s+f.weight,0)
  const pct = Math.round(firedW/appW*100)
  const band = pct >= 80 ? 'CRITICAL' : pct >= 55 ? 'HIGH' : pct >= 30 ? 'MEDIUM' : 'LOW'
  return {...d, flags, firedCount:fired.length, applicable, pct, risk:band, payModes:payModes.slice(0, 3 + (d.domain.length % 5))}
})

export const stats = {
  complaints: complaints.length,
  cases: cases.length,
  domains: domains.length,
  alerts: 7,
  model: 'llama3.1:8b'
}

export { flagSets, catOf, districts, cats }
