import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

async function call(path,opts={}){
  const res=await fetch('/api/v1/'+path,{...opts,headers:{Authorization:'Bearer '+sessionStorage.token,...opts.headers}})
  const body=await res.json()
  if(!res.ok)throw Error(typeof body.detail==='string'?body.detail:JSON.stringify(body.detail))
  return body
}
function Review({doc,onError}){
  const [rows,setRows]=useState([]),[page,setPage]=useState(0),[source,setSource]=useState(null)
  const load=()=>call('documents/'+doc+'/results?offset='+page).then(setRows).catch(onError)
  useEffect(()=>{load()},[doc,page])
  async function save(e,r){
    e.preventDefault()
    try{
      const form=new FormData(e.target)
      const payload=Object.fromEntries(Object.keys(r.payload).map(k=>[k,k==='line_items'?JSON.parse(form.get(k)):form.get(k)||null]))
      await call('invoices/'+r.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:r.revision,payload,confirm_invoice_number:form.has('confirmed'),reason:form.get('reason')})})
      await load()
    }catch(err){onError(err)}
  }
  return <section><h2>Review invoices</h2>
    <button disabled={!page} onClick={()=>setPage(page-50)}>Previous</button> <button disabled={rows.length<50} onClick={()=>setPage(page+50)}>Next</button>
    {source&&<details open><summary>{source.location}</summary><pre>{source.body}</pre></details>}
    {rows.map(r=><form key={r.id+r.revision} onSubmit={e=>save(e,r)}>
      <h3>{r.payload.invoice_number||'Unidentified invoice'} · Revision {r.revision}</h3>
      <p className="warning">{r.errors.join(' · ')||'No validation issues'}</p>
      {r.refs.map(n=><button type="button" key={n} onClick={()=>call('documents/'+doc+'/sources/'+n).then(setSource).catch(onError)}>Source {n}</button>)}
      <div className="fields">{Object.entries(r.payload).map(([k,v])=><label key={k}>{k.replaceAll('_',' ')}
      {k==='line_items'?<textarea name={k} rows="6" defaultValue={JSON.stringify(v,null,2)}/>:<input name={k} defaultValue={v??''}/>}</label>)}</div>
      {r.errors.some(e=>e.startsWith('Check OCR invoice number'))&&<p><label><input type="checkbox" name="confirmed"/> I checked the invoice number against the original</label></p>}
      <input required name="reason" placeholder="Reason for correction"/> <button>Save correction</button>
    </form>)}</section>
}
function Dashboard(){
 const [token,setToken]=useState(sessionStorage.token),[docs,setDocs]=useState([]),[error,setError]=useState(''),[filter,setFilter]=useState(''),[active,setActive]=useState(''),[pair,setPair]=useState([]),[diff,setDiff]=useState(null)
 const fail=e=>setError(e.message)
 const refresh=()=>call('search?'+filter).then(setDocs).catch(fail)
 useEffect(()=>{if(token)refresh()},[filter,token])
 useEffect(()=>{if(docs.some(d=>['processing','queued'].includes(d.status))){const id=setTimeout(refresh,2000);return()=>clearTimeout(id)}},[docs])
 async function upload(e){
   e.preventDefault()
   const form=e.target
   try{
    const result=await call('batches',{method:'POST',body:new FormData(form)})
    setError(result.rejected.length?'Rejected '+result.rejected.join(', '):'')
    form.reset();setFilter('');refresh()
   }catch(err){fail(err)}
 }
 return <main><header><strong>◈ Ledger Lens</strong>{token&&<button onClick={()=>{sessionStorage.clear();location.reload()}}>Sign out</button>}</header>
 {!token?<form onSubmit={e=>{e.preventDefault();sessionStorage.token=e.target.elements.secret.value;setToken(sessionStorage.token)}}><h1>Document workspace</h1><input name="secret" type="password" required placeholder="Access token"/> <button>Open workspace</button></form>:<>
 <h1>Documents</h1>
 {error&&<p role="alert" className="warning">{error} <button onClick={()=>setError('')}>Dismiss</button></p>}
 <form onSubmit={upload}><input name="files" type="file" multiple required accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.xlsx,.xls,.csv"/><button>Upload files</button></form>
 <form onSubmit={e=>{e.preventDefault();setFilter(new URLSearchParams(new FormData(e.target)).toString())}}>
 <input name="query" placeholder="Invoice, supplier or phrase"/> <select name="mode"><option>keyword</option><option>semantic</option><option>hybrid</option></select> <button>Search</button></form>
 <button disabled={pair.length!==2} onClick={()=>call('compare?left='+pair[0]+'&right='+pair[1]).then(setDiff).catch(fail)}>Compare selected ({pair.length}/2)</button>
 {diff&&<pre>{JSON.stringify(diff,null,2)}</pre>}
 <div className="layout"><section>{!docs.length&&<p>No documents to show</p>}
 {docs.map(d=><article key={d.id}><input type="checkbox" aria-label={'Compare '+d.name} checked={pair.includes(d.id)} onChange={e=>{setDiff(null);setPair(e.target.checked?[...pair.slice(-1),d.id]:pair.filter(x=>x!==d.id))}}/>
 <button className="name" onClick={()=>setActive(d.id)}>{d.name}</button>
 <p>{d.status} · {d.done} units processed</p>{d.snippet&&<small>{d.snippet}</small>}
 {d.error&&<p className="warning">{d.error} <button onClick={()=>call('documents/'+d.id+'/retry',{method:'POST'}).then(refresh).catch(fail)}>Retry</button></p>}</article>)}</section>
 {active&&<Review key={active} doc={active} onError={fail}/>}</div></>}
 </main>
}
createRoot(document.getElementById('root')).render(<Dashboard/>)
