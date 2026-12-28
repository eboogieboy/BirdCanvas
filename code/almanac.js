(() => {
  const panel = $('#almanac'), body = $('#alm-body'), status = $('#alm-status');
  const month = $('#alm-month'), species = $('#alm-species');
  let data, busy = false;
  const dates = b => [...new Set([...Object.keys(b.heard), ...b.seen])].sort();
  const pad = n => String(n).padStart(2,'0');
  const date = s => new Date(s+'T12:00:00Z');
  const format = s => date(s).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const ago = d => Math.round((date(data.today)-date(d))/86400000);
  const names = list => list.length ? list.map(b=>b.name).join(', ') : 'None recorded';
  function render(){
    if(!data || !month.value) return;
    const [year,m] = month.value.split('-').map(Number);
    const prev = (year-1)+'-'+pad(m);
    const selected = data.birds.filter(b=>!species.value || b.name===species.value);
    const inMonth = (b,ym)=>dates(b).filter(d=>d.startsWith(ym));
    const count = ym=>selected.filter(b=>inMonth(b,ym).length).length;
    const coverage = ym=>Object.keys(data.days).filter(d=>d.startsWith(ym)).length;
    const dawn = ym=>{
      const times=Object.entries(data.days).filter(([d,t])=>d.startsWith(ym)&&t).map(([,t])=>t).sort();
      return times.length ? times[Math.floor(times.length/2)]+' ('+times.length+' days)' : 'no records';
    };
    $('#alm-stats').textContent = [month.value,prev].map(ym=>{
      const n=species.value?inMonth(selected[0],ym).length:count(ym);
      return ym+' · '+(coverage(ym)||n ? n+(species.value?' days present':' species')+' · '+coverage(ym)+' days analysed':'no records');
    }).join('   /   ');
    $('#alm-dawn').textContent='Garden-wide median first call, 03:00–10:00 · '+dawn(month.value)+' · Last year '+dawn(prev);
    const grid=$('#alm-grid');
    grid.replaceChildren();
    for(const w of ['M','T','W','T','F','S','S']) grid.append(Object.assign(document.createElement('small'),{textContent:w}));
    for(let i=1;i<=new Date(Date.UTC(year,m,0)).getUTCDate();i++){
      const d=month.value+'-'+pad(i), cell=document.createElement('button');
      if(i===1) cell.style.gridColumnStart=(date(d).getUTCDay()+6)%7+1;
      const heard=selected.filter(b=>b.heard[d]), seen=selected.filter(b=>b.seen.includes(d));
      const score=species.value ? (selected[0].heard[d]||0) : heard.length;
      cell.type='button';
      cell.className=score>=10?'many':score>=4?'some':score?'few':d in data.days?'quiet':'unknown';
      cell.textContent=i+(seen.length?'•':'');
      cell.disabled=d>data.today;
      cell.title=format(d)+' · '+score+(species.value?' detections':' species heard');
      cell.onclick=()=>$('#alm-day').textContent=cell.title+' · '+(d in data.days?names(heard):'Audio unavailable')+' · Seen: '+names(seen);
      grid.append(cell);
    }
    $('#alm-day').textContent='Select a date for details. Darker green means more '+(species.value?'detections':'species heard')+'. A dot marks a sighting. Dashes indicate missing audio records.';
    const rows=$('#alm-rows');
    rows.replaceChildren();
    for(const b of selected){
      const all=dates(b), season=all.filter(d=>d.startsWith(year+'-'));
      if(!season.length&&!species.value)continue;
      const row=rows.insertRow();
      for(const value of [b.name,season.length?format(season[0]).slice(0,-5):'—',season.length?format(season.at(-1)).slice(0,-5):'—',season.length])
        row.insertCell().textContent=value;
    }
    $('#alm-year').textContent='First and last records in '+year;
    const absent=data.birds.filter(b=>ago(dates(b).at(-1))>=30).sort((a,b)=>dates(b).at(-1).localeCompare(dates(a).at(-1)));
    $('#alm-away').textContent='No record for 30+ days · '+(absent.slice(0,6).map(b=>b.name+' ('+ago(dates(b).at(-1))+'d)').join(', ')||'None');
    const upcoming=data.birds.filter(b=>dates(b).some(d=>ago(d)>=335&&ago(d)<=365)&&ago(dates(b).at(-1))>30);
    $('#alm-watch').textContent='Watch for these in the next month, based on last year · '+names(upcoming);
  }
  async function load(){
    if(busy)return;
    busy=true;
    status.textContent='Reading garden records…';
    try{
      data=await api('/api/birds/almanac');
      status.textContent=data.birds.length+' species in the archive · '+data.birds.filter(b=>b.seen.length).length+' seen manually · '+Object.keys(data.days).length+' days analysed'+(data.missing?' · Partial history, '+data.missing+' days pending. Refresh shortly.':'')+(data.refresh?' · Updating morning times…':'');
      const old=species.value;
      species.replaceChildren(new Option('All species',''),...data.birds.map(b=>new Option(b.name,b.name)));
      if(data.birds.some(b=>b.name===old))species.value=old;
      month.max=data.today.slice(0,7);
      if(!month.value)month.value=month.max;
      body.hidden=false;
      render();
    }catch(e){status.textContent='Unable to load records. '+e.message}
    finally{busy=false}
  }
  panel.ontoggle=()=>{if(panel.open)load()};
  $('#alm-refresh').onclick=load;
  month.onchange=species.onchange=render;
})();
