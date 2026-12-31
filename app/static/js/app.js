'use strict'
const $ = id => document.getElementById(id)
const page = document.body.dataset.page
const content = $('content')
const modal = $('modal')
let me, start, end, tab, timer, currentChat = 0
const tables = {
  employees: ['employees','departments','attendance','leave','salaries'],
  inventory: ['products','categories','suppliers','movements'],
  customers: ['customers','orders','payments'],
  sales: ['orders','items','invoices','payments','refunds'],
  finance: ['expenses','income','budgets'],
  settings: ['profile','sessions','audit','users','roles','permissions']
}
const fields = {
  employees:'name department designation joined phone email',
  departments:'name', attendance:'employee', leave:'employee start end reason',
  salaries:'employee amount', categories:'name', suppliers:'name phone',
  products:'name sku category supplier price cost minimum',
  customers:'name phone email address notes', expenses:'category day amount notes recurring',
  income:'category day amount notes', budgets:'month amount'
}
const label = key => key.replace(/_/g,' ').replace(/^./,c=>c.toUpperCase())
function node(tag, text, cls) {
  const n = document.createElement(tag)
  if(text!=null) n.textContent = text
  if(cls) n.className = cls
  return n
}
function group(parent, cls='panel') {
  const div = node('div',null,cls)
  parent.append(div)
  return div
}
function toast(text) {
  const box = $('toast')
  ;(modal.open ? modal : document.body).append(box)
  box.hidden = false
  box.textContent = text
  clearTimeout(timer)
  timer = setTimeout(()=>box.hidden=true,4800)
}
window.addEventListener('unhandledrejection',e=>toast(e.reason.message))
function button(text, action, cls) {
  const b = node('button',text,cls)
  b.type = 'button'
  b.onclick = async () => {
    b.disabled = true
    try { await action() } finally { b.disabled=false }
  }
  return b
}
function link(text,href) {
  const a=node('a',text,'btn')
  a.href=href
  return a
}
function closeModal(){
  document.body.append($('toast'))
  modal.close()
  modal.replaceChildren()
}
function openModal(title){
  closeModal()
  modal.replaceChildren()
  const row=group(modal,'row')
  row.append(node('h2',title),button('Close',closeModal))
  modal.showModal()
  return modal
}
async function api(path, data) {
  const form = data instanceof FormData
  const headers = {}
  if(me) headers['X-CSRF'] = me.csrf
  if(!form && data!==undefined) headers['Content-Type']='application/json'
  const res = await fetch('/api/'+path,{method:data===undefined?'GET':'POST',
    headers,body:form?data:JSON.stringify(data)})
  if(res.status===401 && page!=='auth') location.assign('/auth')
  const result = await res.json().catch(()=>({detail:'Server unavailable'}))
  if(!res.ok) throw new Error(result.detail || 'Request failed')
  return result
}
function input(parent,key,value='',options=null,required=true) {
  const box=node('label',label(key))
  const f=node(options?'select':'input')
  f.name=key
  if(options) {
    for(const option of options){
      const [v,t]=Array.isArray(option)?option:[option,option]
      f.add(new Option(t,v))
    }
  } else {
    f.type=key.includes('password')?'password':
      ['joined','start','end','month','day'].includes(key)?'date':
      ['cost','price','minimum','amount','qty','discount','paid','tax','delta'].includes(key)?'number':
      ['remember','recurring','alerts','external'].includes(key)?'checkbox':
      key==='email'?'email':key==='file'?'file':'text'
    if(f.type==='number'){
      f.step=['qty','minimum','delta'].includes(key)?1:0.01
      if(key!=='delta') f.min=key==='qty'?1:0
    }
  }
  if(f.type==='checkbox') f.checked=!!value
  else if(value!=='' && value!=null) f.value=value
  f.required=required && f.type!=='checkbox'
  box.append(f)
  parent.append(box)
  return f
}
function submit(form,title,callback){
  const b=node('button',title,'primary')
  form.append(b)
  form.onsubmit=async event=>{
    event.preventDefault()
    if(b.disabled)return
    b.disabled=true
    const values=Object.fromEntries(new FormData(form))
    for(const check of form.querySelectorAll('[type=checkbox]')) values[check.name]=check.checked
    try{ await callback(values) }finally{ b.disabled=false }
  }
}
let ownerKey=''
function authForm(){
  const form=$('auth'), mode=$('mode').value
  const email=form.elements.email?.value||''
  form.replaceChildren()
  input(form,'email',email)
  if(mode==='register'){
    input(form,'name')
    input(form,'invite')
  }
  if(mode==='owner')input(form,'name').placeholder='Company name'
  if(['login','register','reset','owner'].includes(mode)){
    const pass=input(form,'password')
    pass.autocomplete=mode==='login'?'current-password':'new-password'
    form.append(button('Show / hide',()=>pass.type=pass.type==='password'?'text':'password'))
    if(mode!=='login'){
      pass.minLength=12
      const meter=node('meter')
      meter.max=20
      meter.title='Password length'
      pass.oninput=()=>meter.value=pass.value.length
      form.append(meter)
    }
  }
  if(['reset','verify'].includes(mode)) input(form,'code')
  if(mode==='login'){
    input(form,'otp','',null,false).placeholder='Authenticator, if enabled'
    input(form,'remember')
  }
  submit(form,$('mode').selectedOptions[0].text,async data=>{
    if(mode==='owner')data.code=ownerKey
    const result=await api('auth/'+mode,data)
    if(mode==='owner'){
      ownerKey=''
      $('mode').querySelector('option[value=owner]').remove()
      $('mode').disabled=false
    }
    if(mode==='login')return location.assign('/')
    $('mode').value=({register:'verify',resend:'verify',forgot:'reset'})[mode]||'login'
    authForm()
    toast(result.message)
  })
}
function currency(v){
  return new Intl.NumberFormat('en-IN',{style:'currency',currency:me.company.currency}).format(v)
}
function money(key,value){
  if(value==null) return '—'
  return /price|amount|cost|subtotal|total|paid|due|spending|tax|discount|revenue|profit|income|expenses|cash flow|sales|value/i.test(key)
    && Number.isFinite(Number(value)) ? currency(value) : String(value)
}
function table(parent,rows,actions=null){
  if(!rows.length) return parent.append(node('p','No records in this view.'))
  const cols=Object.keys(rows[0])
  const toolbar=group(parent,'row')
  const filter=input(toolbar,'filter','',null,false)
  let offset=0, sort='', dir=1
  const wrap=group(parent)
  const nav=group(parent,'row')
  function render(){
    const data=rows.filter(r=>Object.values(r).join(' ').toLowerCase().includes(filter.value.toLowerCase()))
    if(sort)data.sort((a,b)=>dir*String(a[sort]).localeCompare(String(b[sort]),'en',{numeric:true}))
    const grid=node('table'), head=grid.createTHead().insertRow()
    for(const key of cols){
      const th=node('th')
      th.append(button(label(key)+(sort===key?(dir===1?' ↑':' ↓'):''),()=>{
        dir=sort===key?-dir:1
        sort=key
        render()
      }))
      head.append(th)
    }
    if(actions)head.append(node('th','Actions'))
    const body=grid.createTBody()
    for(const r of data.slice(offset,offset+10)){
      const tr=body.insertRow()
      for(const key of cols) tr.insertCell().textContent=money(key,r[key])
      if(actions)actions(tr.insertCell(),r)
    }
    wrap.replaceChildren(grid)
    nav.replaceChildren(node('small',data.length+' results · Page '+(1+offset/10)))
    if(offset)nav.append(button('Previous',()=>{offset-=10;render()}))
    if(offset+10<data.length)nav.append(button('Next',()=>{offset+=10;render()}))
  }
  filter.oninput=()=>{offset=0;render()}
  render()
}
function range(parent,refresh){
  const row=group(parent,'row')
  const from=input(row,'start',start), to=input(row,'end',end)
  row.append(button('Apply',()=>{start=from.value;end=to.value;return refresh()}))
  for(const key of ['Today','Week','Month','Year']){
    row.append(button(key,()=>{
      end=me.today
      const d=new Date(end+'T00:00:00Z')
      if(key==='Week')d.setUTCDate(d.getUTCDate()-6)
      if(key==='Month')d.setUTCDate(1)
      if(key==='Year')d.setUTCMonth(0,1)
      start=d.toISOString().slice(0,10)
      return refresh()
    }))
  }
}
function exportsFor(parent,kind){
  const row=group(parent,'row')
  for(const fmt of ['pdf','csv','xlsx','html']){
    const a=link(fmt==='html'?'Print view':fmt.toUpperCase(),'/api/reports/'+kind+'/'+fmt+'?start='+start+'&end='+end)
    a.target='_blank'
    row.append(a)
  }
}
function cards(parent,stats){
  const wrap=group(parent,'cards')
  for(const [k,v] of Object.entries(stats)){
    group(wrap).append(node('small',k),node('strong',money(k,v)))
  }
}
function plot(parent,title,series,type='bar',predicted=null){
  const box=group(parent)
  box.append(node('h3',title))
  const labels=Object.keys(series), values=Object.values(series)
  if(!values.length)return box.append(node('small','No data in this period'))
  if(window.Chart){
    const canvas=node('canvas')
    box.append(canvas)
    const datasets=[{label:title,data:values,borderColor:'#818cf8',backgroundColor:
      type==='doughnut'?['#6366f1','#22c55e','#f59e0b','#ef4444','#8b5cf6']:'#6366f1',tension:.25}]
    if(predicted)datasets.push({label:'Held out',data:predicted,borderColor:'#22c55e'})
    new Chart(canvas,{type,data:{labels,datasets},options:{plugins:{legend:{display:!!predicted||type==='doughnut'}}}})
  }else{
    const max=Math.max(1,...values.map(Math.abs))
    labels.forEach((key,i)=>{
      box.append(node('small',key+' • '+values[i]))
      const bar=group(box,'bar')
      bar.style.width=100*Math.abs(values[i])/max+'%'
    })
  }
}
async function dashboard(){
  content.querySelectorAll('canvas').forEach(n=>window.Chart?.getChart(n)?.destroy())
  const data=await api('dashboard?start='+start+'&end='+end)
  content.replaceChildren()
  range(content,dashboard)
  const row=group(content,'row')
  if(me.rights.includes('sales'))row.append(button('＋ New order',cart,'primary'))
  row.append(link('Explore insights','/assistant'))
  exportsFor(content,'summary')
  cards(content,data.stats)
  const grid=group(content,'grid')
  for(const [key,values] of Object.entries(data.charts)){
    plot(grid,key,values,key==='Expenses'?'doughnut':/Daily|profit|New/.test(key)?'line':'bar')
  }
  content.append(node('h2','Recent orders'))
  table(content,data.recent)
  const log=group(content)
  log.append(node('h3','Your activity'))
  data.activity.forEach(a=>log.append(node('p',a)))
}

const dataFor=k=>api('data/'+k)
const choices=rows=>rows.filter(r=>!r.archived).map(r=>[r.id,r.name+' #'+r.id])
async function edit(kind,r={}){
  const box=openModal((r.id?'Edit ':'Add ')+kind)
  const form=node('form')
  box.append(form)
  for(const key of fields[kind].split(' ')){
    let options=null
    const related={department:'departments',employee:'employees',supplier:'suppliers',
      category:kind==='products'?'categories':null}[key]
    if(related)options=[['','Choose…'],...choices(await dataFor(related))]
    const optional=['department','sku','phone','email','address','designation','supplier','notes'].includes(key)
      || (key==='category' && kind==='products')
    input(form,key,r[key]??(['day','joined','month'].includes(key)?me.today:''),options,!optional)
  }
  submit(form,'Save',async data=>{
    if(!confirm('Save changes?'))return
    await api('data/'+kind+(r.id?'?key='+r.id:''),data)
    closeModal()
    await records()
    toast('Saved')
  })
}
async function perform(path,data={}){
  if(!confirm('Confirm this operation?'))return
  const result=await api(path,data)
  closeModal()
  await records()
  toast(result.message||'Saved')
}
function formAction(title,path,keys,defaults={}){
  const box=openModal(title)
  const f=node('form')
  box.append(f)
  keys.split(' ').forEach(k=>input(f,k,defaults[k],k==='method'?['Cash','UPI','Card']:null))
  submit(f,title,d=>perform(path,d))
}
function upload(path){
  const box=openModal('Upload file')
  const f=node('form')
  box.append(f)
  input(f,'file')
  if(path==='import')box.append(node('p','CSV headers: name,sku,price,cost,minimum,stock'))
  submit(f,'Upload',()=>perform(path,new FormData(f)))
}
function orderId(){
  if(typeof crypto.randomUUID==='function')return crypto.randomUUID()
  const b=crypto.getRandomValues(new Uint8Array(16))
  b[6]=(b[6]&15)|64
  b[8]=(b[8]&63)|128
  const hex=Array.from(b,n=>n.toString(16).padStart(2,'0')).join('')
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-')
}
async function cart(){
  const [products,customers]=await Promise.all([dataFor('products'),dataFor('customers')])
  const box=openModal('New order')
  const f=node('form')
  box.append(f)
  const customer=input(f,'customer','',choices(customers))
  const lines=group(f,'')
  const totals=group(f,'panel')
  const discount=input(f,'discount',0)
  const paid=input(f,'paid',0)
  const method=input(f,'method','Cash',['Cash','UPI','Card'])
  // Android WebView versions before 92 support getRandomValues but lack randomUUID.
  const key=orderId()
  function items(){
    return Array.from(lines.children,row=>({product:Number(row.querySelector('select').value),
      qty:Number(row.querySelector('input').value)}))
  }
  function update(){
    const subtotal=items().reduce((a,line)=>a+Number(products.find(p=>p.id===line.product)?.price||0)*line.qty,0)
    const taxable=subtotal-Number(discount.value)
    const tax=taxable*Number(me.company.tax)/100
    totals.textContent='Subtotal '+currency(subtotal)+' • Tax '+currency(tax)+' • Total '+currency(taxable+tax)
  }
  function add(){
    const row=group(lines,'row')
    input(row,'product','',products.filter(p=>p.stock>0&&!p.archived).map(p=>[p.id,p.name+' · '+currency(p.price)+' × '+p.stock]))
    input(row,'qty',1)
    row.append(button('Remove',()=>{row.remove();update()}))
    update()
  }
  f.oninput=update
  add()
  f.append(button('＋ Item',add),node('p','Payments are recorded only. Collect funds separately.'))
  submit(f,'Issue invoice',async()=>{
    if(!items().length)return toast('Add at least one product')
    if(items().some(item=>!item.product))return toast('No stock available for this line')
    if(!confirm('Create order and deduct stock?'))return
    const result=await api('orders',{customer:Number(customer.value),items:items(),discount:discount.value,
      paid:paid.value,method:method.value,request_id:key})
    box.replaceChildren(node('h2','Order #'+result.id+' · '+currency(result.total)),
      link('Invoice PDF','/api/invoice/'+result.id),button('Done',()=>location.reload()))
  })
}
function issueCode(uid=null){
  const box=openModal(uid?'Verify employee identity':'Create recovery code')
  const form=node('form')
  box.append(node('p',uid?'Confirm the employee’s identity before sharing a verification code.':
    'Your previous recovery code will expire immediately.'),form)
  input(form,'password')
  if(me.otp)input(form,'otp')
  submit(form,'Confirm',async data=>{
    const result=await api(uid?'approve-code/'+uid:'recovery-code',data)
    const target=openModal(uid?'Verification code':'Private recovery code')
    target.append(node('p',uid?'Share privately with this employee. Valid for ten minutes.':
      'Save this code securely. Use once within one year in Reset password.'),
      node('pre',result.code),button('Copy',()=>navigator.clipboard.writeText(result.code)))

  })
}
function actions(cell,r){
  const id=r.id
  const add=(title,fn)=>cell.append(button(title,fn))
  const privileged=me.role!=='Employee'
  const change=action=>add(action,()=>perform('action/'+tab+'/'+id+'/'+action))
  add('View',async()=>{
    const box=openModal(label(tab)+' #'+id)
    box.append(node('pre',JSON.stringify(r,null,2)))
    if(['employees','products'].includes(tab)){
      const img=node('img')
      img.alt='Record photo'
      img.style.maxWidth='100%'
      img.onerror=()=>img.remove()
      img.src='/api/photo/'+tab+'/'+id
      box.append(img)
    }
    if(tab==='customers' && me.rights.includes('sales')){
      const orders=(await dataFor('orders')).filter(o=>o.customer===id)
      table(box,orders)
      table(box,(await dataFor('payments')).filter(p=>orders.some(o=>o.id===p.sale)))
    }
  })
  if(fields[tab] && !['salaries','attendance','leave'].includes(tab) && !r.archived && !r.reversed
    && (privileged||tab==='customers'))add('Edit',()=>edit(tab,r))
  if(privileged && r.archived===false)change('Archive')
  if(privileged && ['employees','products'].includes(tab))add('Photo',()=>upload('photo/'+tab+'/'+id))
  if(tab==='products'){
    if(privileged && !r.archived)add('Stock ±',()=>formAction('Adjust stock','stock/'+id,'delta reason'))
    cell.append(link('Barcode','/api/barcode/'+id))
  }
  if(tab==='salaries')cell.append(link('PDF','/api/salary/'+id))
  if(tab==='attendance'&&!r.checkout)change('Checkout')
  if(tab==='leave'&&r.status==='Pending'){change('Approved');change('Rejected')}
  if(tab==='orders'){
    cell.append(link('Invoice','/api/invoice/'+id))
    if(r.status==='Open')add('Pay',()=>formAction('Record payment','orders/'+id+'/pay','amount method',{amount:r.due}))
    if(privileged&&['Paid','Open'].includes(r.status)){
      for(const reason of ['Returned','Cancelled'])add(reason,()=>perform('orders/'+id+'/return?reason='+reason))
    }
  }
  if(r.reversed===false)change('Reverse')
  if(tab==='sessions')change('Revoke')
  if(tab==='users' && me.invite && me.manual_verification && !r.verified)
    add('Verify employee',()=>issueCode(id))
  if(tab==='users' && r.verified)add('Role',async()=>{
    const roles=await dataFor('roles')
    const box=openModal('Assign role')
    const select=input(box,'role',r.role,roles.filter(x=>x.title!=='Super Admin').map(x=>[x.id,x.title]))
    box.append(button('Assign',()=>perform('role/'+id+'/'+select.value)))
  })
}
async function records(){
  const tabs=$('tabs')
  tabs.replaceChildren()
  const visible=tables[page].filter(k=>!({salaries:'salary',orders:'sales',payments:'sales',
    users:'roles',roles:'roles',permissions:'roles'}[k])||
    me.rights.includes(({salaries:'salary',orders:'sales',payments:'sales',
      users:'roles',roles:'roles',permissions:'roles'})[k]))
  tab=tab||visible[0]
  for(const key of visible)tabs.append(button(label(key),()=>{tab=key;return records()},tab===key?'active':''))
  content.replaceChildren()
  if(tab==='profile')return profile()
  const kind=tab
  const rows=await dataFor(kind)
  if(kind!==tab)return
  const row=group(content,'row')
  if(fields[tab]&&(me.role!=='Employee'||tab==='customers')){
    row.append(button(tab==='attendance'?'Check in':'＋ Add',()=>edit(tab),'primary'))
  }
  if(tab==='products'&&me.role!=='Employee')row.append(button('Import CSV',()=>upload('import')))
  if(['attendance','orders','payments','refunds','movements'].includes(tab))range(content,records)
  if(tab==='orders')row.append(button('＋ New order',cart,'primary'))
  if(['expenses','income','budgets'].includes(tab)){
    range(content,records)
    cards(content,(await api('dashboard?start='+start+'&end='+end)).stats)
  }
  exportsFor(content,tab)
  table(content,rows.filter(r=>{
    const day=r.day||(['orders','payments','refunds','movements'].includes(tab)?
      new Intl.DateTimeFormat('sv-SE',{timeZone:me.company.timezone}).format(new Date(r.created+'Z')):null)
    return !day||day>=start&&day<=end
  }),actions)
}
function profile(){
  const grid=group(content,'grid')
  const form=node('form',null,'panel')
  grid.append(form)
  form.append(node('h3',me.email+' · '+me.role))
  input(form,'name',me.name)
  input(form,'theme',me.preferences.theme||'dark',['light','dark'])
  input(form,'language',me.preferences.language||'en',['en','mr','hi'])
  input(form,'alerts',me.preferences.alerts??true)
  submit(form,'Update profile',async d=>{await api('profile',d);location.reload()})
  if(me.invite){
    const company=node('form',null,'panel')
    grid.append(company)
    company.append(node('h3','Company'),node('p','Employee invitation: '+me.invite))
    for(const k of ['name','currency','timezone','tax'])input(company,k,me.company[k])
    submit(company,'Save company',async d=>{await api('company',d);location.reload()})
  }
  const security=group(grid)
  security.append(node('h3','Account security'))
  for(const action of ['password',me.otp?'disable':'prepare','deactivate']){
    const title={password:'Change password',disable:'Disable 2FA',prepare:'Set up 2FA',deactivate:'Deactivate'}[action]
    if(action==='deactivate'&&me.role==='Super Admin')continue
    security.append(button(title,()=>{
      const f=node('form')
      openModal(title).append(f)
      input(f,'password')
      if(me.otp)input(f,'otp')
      if(action==='password')input(f,'new_password')
      submit(f,'Confirm',async data=>{
        if(!confirm(title+'?'))return
        const result=await api('security/'+action,data)
        if(result.secret){
          const form=node('form')
          openModal('Add this key to your authenticator').append(node('pre',result.secret),form)
          input(form,'otp')
          submit(form,'Enable',async d=>{
            await api('security/enable',{...data,...d,secret:result.secret})
            location.assign('/auth')
          })
        }else location.assign('/auth')
      })
    }))
  }
  security.append(button('Recovery code',()=>issueCode()),button('Log out everywhere',()=>logout(true)))
}

async function chat(){
  const history=await api('chat')
  const current=history.find(h=>h.id===currentChat)
  content.replaceChildren()
  const row=group(content,'row')
  row.append(button('＋ New',()=>{currentChat=0;return chat()}))
  const select=input(row,'conversation',currentChat,[[0,'New conversation'],...history.map(h=>[h.id,h.title])])
  select.onchange=()=>{currentChat=Number(select.value);chat()}
  const search=input(row,'search','',null,false)
  search.oninput=()=>history.forEach((h,i)=>{
    select.options[i+1].hidden=!JSON.stringify(h).toLowerCase().includes(search.value.toLowerCase())
  })
  if(current){
    row.append(button('Rename',async()=>{
      const title=prompt('Title',current.title)
      if(title?.trim()){await api('chat/'+currentChat+'?title='+encodeURIComponent(title),{});await chat()}
    }),button('Delete',async()=>{
      if(confirm('Delete conversation?')){
        await api('chat/'+currentChat,{})
        currentChat=0
        await chat()
      }
    }))
  }
  const messages=group(content,'')
  const f=node('form',null,'panel')
  content.append(f)
  const suggestions=group(f,'row')
  const q=input(f,'question')
  const lang=input(f,'language',me.preferences.language||'en',['en','mr','hi'])
  input(f,'external',false)
  f.append(node('small','External allows sending this question to the configured provider. Never include private information.'))
  for(const title of ['Today sales','Monthly profit','Low stock','Pending payments','Forecast sales']){
    suggestions.append(button(title,()=>{q.value=title;q.focus()}))
  }
  for(const m of current?.messages||[]){
    const box=group(messages)
    box.append(node('h3',m.question),node('pre',m.answer),
      button('Copy',()=>navigator.clipboard.writeText(m.answer)),
      button('Regenerate',()=>{q.value=m.question;f.requestSubmit()}))
    if(window.speechSynthesis)box.append(button('Speak',()=>speechSynthesis.speak(new SpeechSynthesisUtterance(m.answer))))
  }
  submit(f,'Ask Copilot',async data=>{
    const result=await api('chat',{...data,chat:currentChat})
    currentChat=result.id
    await chat()
    window.scrollTo(0,document.body.scrollHeight)
  })
  const docs=node('form',null,'panel')
  content.append(docs)
  docs.append(node('h3','Local PDF / CSV excerpt search'))
  input(docs,'file')
  input(docs,'question')
  submit(docs,'Find passages',async()=>{
    const data=await api('document',new FormData(docs))
    openModal('Document matches').append(node('pre',JSON.stringify(data,null,2)))
  })
}
async function analytics(){
  const row=group(content,'row')
  const metric=input(row,'metric','sales',['sales','expenses','demand','segments'])
  const pid=input(row,'product','',me.rights.includes('inventory')?choices(await dataFor('products')):[])
  pid.parentElement.hidden=true
  metric.onchange=()=>pid.parentElement.hidden=metric.value!=='demand'
  const result=group(content,'')
  row.append(button('Train & evaluate',async()=>{
    const data=await api('train/'+metric.value+'?product='+(pid.value||0),{})
    result.replaceChildren()
    if(Array.isArray(data))return table(result,data)
    if(data.warning)result.append(node('p',data.warning))
    if(data.actual){
      plot(result,'Actual vs forecast',Object.fromEntries(data.months.map((m,i)=>[m,data.actual[i]])),'line',data.validation)
    }
    if(data.selected)cards(result,{'Next month estimate':data.next_month,'MAE':data.model.MAE,
      'RMSE':data.model.RMSE,'Baseline MAE':data.baseline.MAE})
    result.append(node('pre',JSON.stringify(data,null,2)))
  },'primary'))
  result.append(node('p','Train on completed calendar months. Forecasts are estimates.'))
}
function reports(){
  content.replaceChildren()
  range(content,reports)
  const map={dashboard:['summary','comparison'],sales:['orders','payments','pending','refunds'],
    employees:['employees','attendance'],inventory:['products','movements'],customers:['customers'],
    finance:['expenses','income','budgets']}
  const grid=group(content,'grid')
  for(const right of me.rights){
    for(const key of map[right]||[]){
      const box=group(grid)
      box.append(node('h3',label(key)))
      exportsFor(box,key)
    }
  }
  content.append(node('small','Date filters apply to activity and summary reports. Comparison uses current and previous months.'))
}
async function logout(all=false){
  await api('logout?all_devices='+all,{})
  location.assign('/auth')
}
async function boot(){
  if(page==='auth'){
    ownerKey=new URLSearchParams(location.hash.slice(1)).get('owner')
    if(ownerKey){
      history.replaceState(null,'',location.pathname)
      $('mode').add(new Option('Create your first owner account','owner',true,true))
      $('mode').disabled=true
    }
    $('mode').onchange=authForm
    return authForm()
  }
  me=await api('me')
  start=me.today.slice(0,8)+'01'
  end=me.today
  const rights={assistant:'copilot',settings:null}
  const allowed=k=>k==='settings'||me.rights.includes(rights[k]||k)
  if(!allowed(page))return location.replace(me.rights.includes('sales')?'/sales':'/settings')
  document.querySelectorAll('[data-nav]').forEach(a=>{a.hidden=!allowed(a.dataset.nav)})
  document.body.classList.toggle('light',(localStorage.theme||me.preferences.theme)==='light')
  $('menu').onclick=()=>document.body.classList.toggle('fold')
  $('theme').onclick=()=>localStorage.theme=document.body.classList.toggle('light')?'light':'dark'
  $('account').textContent=me.name
  $('account').onclick=()=>{
    openModal(me.role).append(link('Settings','/settings'),button('Log out',()=>logout()))
  }
  $('bell').textContent='Alerts '+(me.preferences.alerts===false?'':me.notifications.length)
  $('bell').onclick=async()=>{
    me=await api('me')
    const box=openModal('Notifications')
    async function mark(id){
      await api('read/'+id,{})
      closeModal()
      $('bell').textContent='Alerts'
    }
    box.append(button('Read all',()=>mark(0)))
    for(const n of me.notifications)box.append(button(n.text,()=>mark(n.id)))
  }
  $('search').onchange=async event=>{
    const query=event.target.value.toLowerCase()
    const box=openModal('Workspace results')
    for(const k of ['customers','inventory','employees','sales']){
      if(!allowed(k))continue
      const rows=await dataFor(tables[k][0])
      box.append(link(label(k),'/'+k))
      table(box,rows.filter(r=>Object.values(r).join(' ').toLowerCase().includes(query)))
    }
  }
  document.addEventListener('keydown',e=>{
    if(e.key==='/'&&!modal.open&&!e.target.closest('input,textarea,select')){
      e.preventDefault()
      $('search').focus()
    }
  })
  if(window.lucide){
    const icons=['layout-dashboard','sparkles','users','package','contact','receipt','wallet','chart-line','files','settings']
    document.querySelectorAll('[data-nav]').forEach((a,i)=>{const icon=node('i');icon.dataset.lucide=icons[i];a.prepend(icon)})
    lucide.createIcons({attrs:{width:18,height:18}})
  }
  content.className=''
  await ({dashboard,assistant:chat,analytics,reports}[page]||records)()
  if(page==='dashboard')setInterval(()=>{if(!document.hidden&&!modal.open)dashboard()},60000)
}
boot()
