'use strict'
const by = id => document.getElementById(id)
function node(tag, text, cls) {
  const n = document.createElement(tag)
  if (text !== undefined) n.textContent = text
  if (cls) n.className = cls
  return n
}
const notify = s => { by('notice').textContent = s }
async function api(path, options) {
  const res = await fetch(path, options)
  if (!res.headers.get('content-type')?.includes('application/json')) throw Error('Connection interrupted. Try again.')
  const result = await res.json()
  if (!res.ok) throw Error(result.error || 'Unable to complete this request.')
  return result
}

function comparison(rows) {
  const target = by('rows')
  const tallest = Math.max(1, ...rows.map(r => r.measures.rhythm?.longest[1] || 0))
  target.replaceChildren()
  for (const row of rows) {
    const article = node('article')
    const header = node('header')
    const title = node('div', undefined, 'titleline')
    title.append(node('h3', row.name), node('span', row.words+' words, '+row.sentences+' sentences'))
    header.append(title, node('strong', row.status))
    article.append(header)
    const r = row.measures.rhythm
    if (r) {
      const section = node('div', undefined, 'rhythm')
      const stats = node('div',undefined,'stats')
      for (const [k,label] of [['mean','Mean'],['median','Median'],['sd','Std. dev.']]) {
        const col = node('div')
        col.append(node('span',label),node('b',String(Number(r[k].toFixed(2)))))
        stats.append(col)
      }
      const graph = node('div')
      const bars = node('div', undefined,'beats'+(r.beats.length>12?' many':''))
      for (const [i,n] of r.beats.entries()) {
        const bar = node('i', undefined, i+1===r.longest[0]?'peak':'')
        bar.title = 'Sentence '+(i+1)+', '+n+' words'
        bar.style.height = Math.max(2, 54*n/tallest)+'px'
        bar.append(node('span',n))
        bars.append(bar)
      }
      graph.append(bars, node('small',(row.sentences>64?'First 64 shown. ':'')+
        'Longest sentence is number '+r.longest[0]+' ('+r.longest[1]+' words).'))
      section.append(stats,graph)
      article.append(section)
    }
    const ranks = node('div',undefined,'ranks')
    for (const [k,label] of [['terms','Word frequency'],['openings','Opening words']]) {
      const pairs = row.measures[k]
      if (!pairs) continue
      const detail = node('details')
      detail.append(node('summary', label+(pairs.length?'  ('+pairs.length+')':'')))
      const list = node('ol')
      for (const [word,n] of pairs) {
        const li = node('li')
        li.append(node('b',n),node('span',word))
        list.append(li)
      }
      detail.append(pairs.length?list:node('p','No words remain after filtering.'))
      ranks.append(detail)
    }
    article.append(ranks)
    target.append(article)
  }
  by('insight').textContent = rows[0].measures.rhythm ?
    'Each bar represents one sentence. The longest spans '+tallest+' words. All charts share the same scale.' :
    'Open a list to explore the selected words and counts.'
}

if (by('choose')) {
  let stories = [], results = [], pending = false
  async function update(files) {
    if (pending) return
    if (files.length > 8) return notify('Select up to eight stories.')
    if (files.some(f=>!f.name.toLowerCase().endsWith('.txt')||!f.size||f.size>192*1024)) {
      return notify('Choose non-empty .txt files up to 192 KiB each.')
    }
    stories = files
    notify('')
    by('tray').replaceChildren()
    by('clear').hidden = !files.length
    by('peek').hidden = !files.length
    by('peek').open = false
    by('peek').querySelector('div').replaceChildren()
    for (const [i,f] of files.entries()) {
      const li = node('li',f.name)
      const btn = node('button','×')
      btn.type='button'
      btn.setAttribute('aria-label','Remove '+f.name)
      btn.onclick=()=>update(stories.filter((_,j)=>j!==i))
      li.append(btn)
      by('tray').append(li)
    }
  }
  by('peek').ontoggle = async () => {
    if (!by('peek').open) return
    const box = by('peek').querySelector('div')
    const copy = stories
    const values = await Promise.all(copy.map(async f=>[f.name,await f.slice(0,2000).text()]))
    if (copy!==stories) return
    box.replaceChildren()
    for (const [name,s] of values) box.append(node('strong',name),node('p',s+(s.length===2000?'…':'')))
  }
  by('samples').onclick = async () => {
    try {
      const samples = await api('/samples')
      update(samples.map(f=>new File([f.text],f.name,{type:'text/plain'})))
      by('choose').scrollIntoView({block:'nearest'})
    } catch(e) {notify(e.message)}
  }
  by('files').onchange=e=>{ update(stories.concat([...e.target.files])); e.target.value='' }
  by('clear').onclick=()=>update([])
  by('drop').ondragover=e=>{ e.preventDefault(); by('drop').classList.add('over') }
  by('drop').ondragleave=()=>by('drop').classList.remove('over')
  by('drop').ondrop=e=>{
    e.preventDefault()
    by('drop').classList.remove('over')
    update(stories.concat([...e.dataTransfer.files]))
  }
  by('choose').onsubmit=async e=>{
    e.preventDefault()
    if (pending) return
    const choices = new FormData(e.target).getAll('show')
    if (!stories.length) return notify('Choose stories or try the three examples first.')
    if (!choices.length) return notify('Choose at least one measure.')
    pending=true
    e.target.querySelectorAll('button,input').forEach(n=>n.disabled=true)
    by('samples').disabled=true
    by('read').textContent='Comparing…'
    notify('Reading '+stories.length+' '+(stories.length===1?'story':'stories')+'…')
    try {
      const keys=await Promise.all(stories.map(async f=>{
        const hashed = await crypto.subtle.digest('SHA-256',await f.arrayBuffer())
        return Array.from(new Uint8Array(hashed),b=>b.toString(16).padStart(2,'0')).join('')
      }))
      const unique = [...new Set(keys)]
      const jobs = unique.slice(), completed = new Map()
      async function next() {
        while (jobs.length) {
          const key = jobs.shift()
          const body = new FormData()
          body.append('story',stories[keys.indexOf(key)])
          choices.forEach(k=>body.append('show',k))
          for (let n=0;n<15;n++) {
            const result=await api('/inspect',{method:'POST',body})
            if (result.status!=='reading') {
              if (result.sha256!==key) throw Error('The file changed. Please select it again.')
              completed.set(key,result)
              break
            }
            await new Promise(done=>setTimeout(done,1000))
          }
          if (!completed.has(key)) throw Error('A matching story is still processing. Try again shortly.')
        }
      }
      const outcomes=await Promise.allSettled(Array.from({length:Math.min(4,jobs.length)},next))
      const failed=outcomes.find(r=>r.status==='rejected')
      if (failed) throw failed.reason
      results=keys.map((key,i)=>{
        const r=completed.get(key)
        return {...r,name:stories[i].name,status:keys.indexOf(key)!==i?'Duplicate in batch':
                (r.status==='cached'?'Cache hit':'New analysis')}
      })
      comparison(results)
      by('start').hidden=true
      by('results').hidden=false
      notify('')
      by('results').querySelector('h1').focus({preventScroll:true})
      window.scrollTo(0,0)
    } catch(err) {notify(err.message)}
    finally {
      e.target.querySelectorAll('button,input').forEach(n=>n.disabled=false)
      by('samples').disabled=pending=false
      by('read').textContent='Compare stories'
    }
  }
  by('reset').onclick=()=>{
    by('results').hidden=true
    by('start').hidden=false
    by('read').focus()
    by('choose').scrollIntoView({block:'center'})
  }
  by('save').onclick=()=>{
    const u=URL.createObjectURL(new Blob([JSON.stringify(results,null,2)],{type:'application/json'}))
    const link=node('a')
    link.href=u
    link.download='fable-comparison.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(u),1500)
  }
}
if (by('publish')) by('publish').onclick=async ()=>{
  by('publish').disabled=true
  notify('Updating the library…')
  try {
    await api('/publish',{method:'POST',headers:{'X-Fable':'publish'}})
    location.reload()
  } catch(err) {notify(err.message);by('publish').disabled=false}
}
