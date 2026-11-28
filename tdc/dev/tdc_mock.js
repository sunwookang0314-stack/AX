(function(){
  const pad=n=>String(n).padStart(2,'0'); const ymd=d=>`${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
  const day=k=>{const d=new Date(); d.setDate(d.getDate()+k); return ymd(d);};
  const now=new Date(); const soon=new Date(now.getTime()+20*60000); const hm=d=>`${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const old=Date.now()-10*86400000, fresh=Date.now()-3600000;
  const SID='11111111-2222-4333-8444-555555555555';
  let rows=(new URLSearchParams(location.search).get('empty'))?[]:[
    {id:'u1',title:'장학금 서류 제출',due:day(-1),hard:true,status:'open',createdAt:fresh},
    {id:'t1',title:'몇분컷 Studio 설정',due:day(1),link:{kind:'url',target:'https://studio.youtube.com',label:'YouTube Studio'},next:'동영상 언어를 한국어로 바꾸기',status:'open',createdAt:fresh},
    {id:'t2',title:'지원사업 신청서 제출',due:day(4),hard:true,status:'open',createdAt:fresh},
    {id:'t5',title:'블로그 글 정리',status:'open',createdAt:old}];
  let seq=0;
  const subs=[]; const emit=()=>{const snap={docs:rows.map(r=>({id:r.id,data:()=>{const {id,...x}=r;return JSON.parse(JSON.stringify(x));}})),metadata:{fromCache:false,hasPendingWrites:false}}; subs.forEach(f=>f(snap));};
  const db={collection:(p)=>({onSnapshot:(n)=>{subs.push(n); setTimeout(emit,0); return ()=>{};},
    doc:(id)=>({update:async(d)=>{const r=rows.find(x=>x.id===id); Object.assign(r,JSON.parse(JSON.stringify(d))); window.__log.push(['update',id,d]); emit();}}),
    add:async(d)=>{const id='n'+(++seq); rows.push({id,...JSON.parse(JSON.stringify(d))}); window.__log.push(['add',id,d]); emit(); return {id};}})};
  const H='C:\\Users\\me';
  const D=(name)=>({name,isFile:false,isDirectory:true,isSymbolicLink:false}), F=(name)=>({name,isFile:true,isDirectory:false,isSymbolicLink:false});
  const FS={[H]:[D('Desktop'),D('Documents'),D('Downloads'),D('youtube'),D('AppData'),D('.claude'),F('NTUSER.DAT')],
    [H+'\\Desktop']:[F('판정시트_v2.xlsx'),F('IR_draft.pptx'),F('바로가기.lnk')],
    [H+'\\Documents']:[D('사업계획'),F('운동기록.xlsx')],
    [H+'\\Documents\\사업계획']:[F('사업계획서_최종.hwp'),F('사업계획서_초안.hwp')],
    [H+'\\Downloads']:[F('견적서_양식.docx')],
    [H+'\\youtube']:[D('node_modules'),D('ax')],
    [H+'\\youtube\\ax']:[F('4화_썸네일_3안.png')],
    [H+'\\AppData']:[F('secret.txt')],
    '~/.claude/projects':[D('C--Users-me-youtube')],
    '~/.claude/projects/C--Users-me-youtube':[F(SID+'.jsonl')]};
  const SESS=JSON.stringify({type:'user',cwd:'C:\\Users\\me\\youtube',message:{content:'4화 판정시트 정리하고 썸네일 3안 뽑자'}})+'\n';
  window.__log=[]; window.__opened=null; window.__exec=null;
  const desktop={
    notification:{show:async(o)=>{window.__log.push(['notify',o.body]);}},
    permissions:{state:async(k)=>{const all={'menu-bar':'granted',overlay:'granted',notifications:'granted',shortcuts:'granted','full-access':'granted'}; return k?all[k]:all;},request:async()=>({'full-access':'granted'}),manage:async()=>{}},
    window:{setOptions:async()=>{},getOptions:async()=>({applied:{}}),show:async()=>{},hide:async()=>{},place:async()=>{}},
    tray:{set:async()=>{}},globalShortcut:{register:async()=>{}},app:{dock:{setIcon:async()=>{}}},install:{state:async()=>'installed'},
    os:{homedir:async()=>H},
    fs:{readdir:async(p)=>{window.__log.push(['readdir',p]); if(FS[p]) return FS[p]; throw new Error('ENOENT '+p);},
      stat:async(p)=>({mtimeMs:Date.now()-(p.includes('초안')?40:1)*86400000,size:400,isFile:true,isDirectory:false,isSymbolicLink:false}),
      readFile:async(p)=>{if(p.endsWith('.jsonl')) return SESS; throw new Error('ENOENT');}},
    shell:{openPath:async(p)=>{window.__opened=p;}},childProcess:{exec:async(c,o)=>{window.__exec=[c,o&&o.cwd]; return {stdout:'',stderr:'',code:0};}}};
  const mode=new URLSearchParams(location.search).get('sample')||'ok';
  const sample=async()=>({text:''});
  sample.json=async(prompt)=>{
    window.__log.push(['sample',prompt.length]);
    if(mode==='hang') return new Promise(()=>{});
    if(mode==='deny') { const e=new Error('no'); e.code='not_granted'; throw e; }
    const list=JSON.parse(prompt.slice(prompt.indexOf('할 일:\n')+5));
    await new Promise(r=>setTimeout(r,200));
    return list.map(x=>({i:x.i,next:`${x.title} 첫 줄 하기`,due:x.guess?day(5):null,pick:x.cands.length?x.cands.length-1:-1}));
  };
  const permissions={state:async(n)=>{window.__log.push(['perm',n]); return mode==='deny'?'denied':mode==='prompt'?'prompt':'granted';}};
  const caps={db,desktop,sample,permissions};
  window.claude={use:async(name)=>caps[name]||null};
})();
