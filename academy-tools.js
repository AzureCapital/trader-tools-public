/* Trader Tools (Nederlands). Hub voor de academy: vervangt de Engelse hub.
   Laadt releases/trader-tools-nl/widgets/*.js en tt-nl.css vanaf jsDelivr (repo main).
   Gegenereerd vanuit releases/trader-tools-english/academy-tools.js; zie README.md. */
(function () {
  'use strict';
  if (window.__azAcademyTools) return;
  window.__azAcademyTools = true;

  var BASE = 'https://cdn.jsdelivr.net/gh/AzureCapital/trader-tools-public@main/widgets/';
  var CSS_URL = 'https://cdn.jsdelivr.net/gh/AzureCapital/trader-tools-public@main/tt-nl.css';
  // Academy-project: login, journal, Mentor Mode, Azure-picks, algo-historie (openbare sleutel, staat ook in academy.js).
  var SB_URL = 'https://cwzagbpgqlsvpnjfzbhv.supabase.co';
  var SB_KEY = 'sb_publishable_RD4q6pscDkbFOExRGcg-Ug_oynYkRqA';
  // Trader Tools-project: alleen de marktdata-functies (FMP, CFTC, Claude). Geen login nodig.
  var FN = 'https://yfjtwjybipylwqndaxge.supabase.co/functions/v1/';
  var PAGE_MEMBER = 'trader-tools', PAGE_STAFF = 'edu-trader-tools';

  // Volgorde = volgorde op het overzicht. sb: tool heeft de Supabase-functies nodig.
  var TOOLS = [
    { id: 'stock-grader', group: 'Analyse', tag: 'Aandelen', name: 'Stock grader', desc: 'Grade elk aandeel van A+ tot F op omzet en kasstroom, met uitleg waarom.', script: 'stock-grader.js', root: 'aztt-stock-grader' },
    { id: 'kalender', group: 'Analyse', tag: 'Live', name: 'Economische kalender', desc: 'Welke cijfers komen eraan, met uitkomst en verwachting in jouw tijdzone.', script: 'economic-calendar.js', root: 'aztt-economic-calendar' },
    { id: 'dagrecap', group: 'Analyse', tag: 'Dagelijks', name: 'Dagrecap', desc: 'Het belangrijkste nieuws per instrument, met bronnen.', script: 'daily-recap.js', root: 'aztt-daily-recap' },
    { id: 'cot-correlatie', group: 'Analyse', tag: 'Gevorderd', name: 'COT en correlatie', desc: 'Hoe de grote spelers staan, en welke trades eigenlijk hetzelfde risico zijn.', script: 'cot-correlation.js', root: 'aztt-cot-correlation' },
    { id: 'positiegrootte', group: 'Plannen en uitvoeren', tag: 'Risico', name: 'Positiegrootte', desc: 'Precies weten hoeveel je inzet, vanuit je risico en stop loss.', script: 'position-size.js', root: 'aztt-position-size' },
    { id: 'prop-firm', group: 'Plannen en uitvoeren', tag: 'Challenge', name: 'Prop firm-planner', desc: 'Je slagingskans doorrekenen en bijhouden hoeveel ruimte je vandaag nog hebt.', script: 'prop-firm.js', root: 'aztt-prop-firm' },
    { id: 'trading-journal', group: 'Evalueren', tag: 'Discipline', name: 'Tradingjournal', desc: 'Log je trades, meet je discipline en krijg feedback van je educator.', script: 'trading-journal.js', root: 'aztt-trading-journal' },
  ];

  var view = null;      // null = overzicht, anders index in TOOLS
  var loaded = {};      // script al geladen per bestand

  function st() { try { return state; } catch (e) { return null; } } // 'state' komt uit academy.txt
  function isStaff() { var s = st(); return !!s && ['educator','head_of_education','admin'].includes(s.role); }
  function myPage() { return isStaff() ? PAGE_STAFF : PAGE_MEMBER; }
  function onToolsPage() { var s = st(); return !!s && (s.page === PAGE_MEMBER || s.page === PAGE_STAFF); }
  function esc(t) { return String(t).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  // ---------- menu ----------
  function addNav() {
    try {
      if (typeof ICONS === 'object' && ICONS && !ICONS.tools) {
        ICONS.tools = '<path d="M4 20h16"/><path d="M6 16l4-5 3 3 5-7"/><circle cx="18" cy="7" r="1.6"/>';
      }
      var item = function (id) { return { id: id, label: 'Trader Tools', icon: 'tools' }; };
      if (typeof NAV_ITEMS !== 'undefined' && !NAV_ITEMS.some(function (x) { return x.id === PAGE_MEMBER; })) {
        var p = NAV_ITEMS.findIndex(function (x) { return x.id === 'profile'; });
        NAV_ITEMS.splice(p < 0 ? NAV_ITEMS.length : p, 0, item(PAGE_MEMBER));
      }
      if (typeof EDUCATOR_NAV_BASE !== 'undefined' && !EDUCATOR_NAV_BASE.some(function (x) { return x.id === PAGE_STAFF; })) {
        var q = EDUCATOR_NAV_BASE.findIndex(function (x) { return x.id === 'edu-support'; });
        EDUCATOR_NAV_BASE.splice(q < 0 ? EDUCATOR_NAV_BASE.length : q, 0, item(PAGE_STAFF));
      }
    } catch (e) { console.warn('Trader Tools: menu niet aangepast', e); }
  }

  // ---------- stijl van het overzicht (academy-variabelen) + bescherming van de tools ----------
  function addCss() {
    if (document.getElementById('az-academy-tools-css')) return;
    var s = document.createElement('style');
    s.id = 'az-academy-tools-css';
    s.textContent = [
      '.aztl-groups h2{font-family:var(--sans);font-size:12.5px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-soft);margin:26px 0 12px}',
      '.aztl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}',
      '.aztl-card{display:flex;flex-direction:column;gap:8px;text-align:left;width:100%;padding:20px;border-radius:var(--radius-m);border:1px solid var(--line);background:var(--paper);box-shadow:var(--shadow-1);color:var(--ink);font:inherit;cursor:pointer;transition:transform .15s,box-shadow .15s,border-color .15s}',
      '.aztl-card:hover,.aztl-card:focus-visible{transform:translateY(-2px);box-shadow:var(--shadow-2);border-color:var(--azure);outline:none}',
      '.aztl-card .t{font-size:11.5px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--azure-dark)}',
      '.aztl-card .n{font-family:var(--serif);font-size:20px;color:var(--deep)}',
      '.aztl-card .d{font-size:14px;line-height:1.5;color:var(--ink-soft)}',
      '.aztl-card .o{margin-top:auto;padding-top:6px;font-size:13.5px;font-weight:600;color:var(--azure-dark)}',
      '.aztl-switch{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--ink-soft)}.aztl-switch select{max-width:230px;padding:10px 14px;border:1px solid var(--line);border-radius:12px;background:var(--paper);color:var(--ink);font:inherit}@media(max-width:600px){.aztl-bar{flex-wrap:wrap}.aztl-switch{width:100%}.aztl-switch select{max-width:none;flex:1}}',
      '.aztl-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}',
      '.aztl-back{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:8px 14px;font-size:14px;font-weight:600}',
      '.aztl-back:hover{border-color:var(--azure)}',
      '.aztl-note{font-size:13px;color:var(--ink-soft)}',
      '.aztl-tool{min-width:0}',
      /* Educator-inlog van de losse tools is niet nodig: rollen komen uit de academy. */
      '.aztl-tool .edu{display:none!important}',
      /* Inloggen en uitloggen gaat via de academy, niet via de losse tools. */
      '.aztl-tool #azj-loginBar,.aztl-tool #azj-acctOut,.aztl-tool #azj-acctOutBtn{display:none!important}'
      ,'.aztl-workbench{margin:24px 0;padding:24px;background:var(--paper,#fff);border:1px solid var(--line,#D2E3E1);border-radius:16px;color:var(--ink,#0D292A);font:14px/1.6 var(--sans,Arial)}.aztl-workbench h2{font-size:22px;margin:0 0 12px}.aztl-workbench h3{font-size:15px;margin:18px 0 8px}.aztl-workbench label{display:flex;flex-direction:column;gap:6px;font-weight:600;margin:12px 0}.aztl-workbench input,.aztl-workbench textarea,.aztl-workbench select{width:100%;padding:12px;border:1px solid var(--line,#bdd5d2);border-radius:8px;background:var(--paper,#fff);color:inherit;font:inherit}.aztl-workbench button{border:1px solid var(--line,#bdd5d2);border-radius:8px;padding:10px 14px;background:var(--paper,#fff);color:inherit;font:600 14px var(--sans,Arial);cursor:pointer}.aztl-workbench button:focus-visible,.aztl-workbench summary:focus-visible{outline:3px solid #03BEB3;outline-offset:3px}.aztl-workbench button:disabled{opacity:.6;cursor:default}.aztl-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.aztl-row label{flex:1;min-width:180px}.aztl-pre{white-space:pre-wrap;overflow-wrap:anywhere}.aztl-feedback{padding:14px;border-left:3px solid #03BEB3;margin:12px 0;background:rgba(3,190,179,.06)}.aztl-workbench details{margin:12px 0;border:1px solid var(--line,#D2E3E1);border-radius:10px;padding:14px}.aztl-workbench summary{cursor:pointer;font-weight:600}.aztl-review-detail{padding-top:8px}@media(max-width:600px){.aztl-workbench{padding:16px}.aztl-row>button{width:100%}}'
      ,'.aztl-tool .hero .tag{background:transparent!important;border:0!important;box-shadow:none!important;padding:0!important;border-radius:0!important;color:inherit!important}.aztl-tool .rc .btn{background:var(--surface,#fff)!important;color:var(--ink,#0D292A)!important;border-color:var(--line,#D2E3E1)!important}.aztl-tool .src,.aztl-tool .meta{overflow-wrap:anywhere}'
      ,'.aztl-tool .aztl-live-market{display:block;margin:20px;padding:18px;border:1px solid var(--line,#D2E3E1);border-radius:14px;background:var(--surface,#fff);color:var(--ink,#0D292A);font:14px/1.5 var(--sans,Arial)}.aztl-tool .aztl-live-market summary{cursor:pointer;font-size:17px;font-weight:700}.aztl-tool .aztl-live-market p{margin:10px 0 16px;color:var(--ink-2,#4B6664)}.aztl-tool .aztl-live-market:not([open])>.aztl-live-slot{display:none}'
    ].join('\n');
    document.head.appendChild(s);
    shieldSvgRule();
  }

  // De academy zet met 'svg{width:18px;height:18px}' elke svg op icoongrootte. Dat zou de grafieken in de tools
  // platdrukken. We beperken die ene regel tot alles buiten de tools; specificiteit 0 houdt de rest van de
  // academy gelijk (elke andere svg-regel van de academy wint nog steeds).
  function shieldSvgRule() {
    var done = 0;
    Array.prototype.forEach.call(document.styleSheets, function (sh) {
      var rules; try { rules = sh.cssRules; } catch (e) { return; }
      Array.prototype.forEach.call(rules || [], function (r) {
        if (r.type === 1 && r.selectorText === 'svg' && r.style && r.style.width === '18px') {
          try { r.selectorText = ':where(svg:not(.aztl-tool *))'; done++; } catch (e) {}
        }
      });
    });
    return done;
  }

  // Handmatige werkbladen blijven bruikbaar wanneer de externe databron ontbreekt.
  var noteDrafts = {};
  async function toolClient() { shareClient(); return (await window.__azSb[SB_URL]); }
  function noteShell(title) {
    var section=document.createElement('section');section.className='aztl-workbench';
    section.innerHTML='<h2>'+esc(title)+'</h2><div class="aztl-wbody" role="status">Laden…</div>';
    return section;
  }
  function noteMarkup(n) {
    return '<p><strong>'+esc(n.instrument||'Geen instrument')+'</strong> · '+esc(new Date(n.submitted_at||n.updated_at).toLocaleString('nl-NL'))+'</p>'+ 
      '<h3>Observaties en cijfers</h3><p class="aztl-pre">'+esc(n.analysis)+'</p><h3>Mijn conclusie en plan</h3><p class="aztl-pre">'+esc(n.plan)+'</p><h3>Bronnen en peildatum</h3><p class="aztl-pre">'+esc(n.sources||'Niet ingevuld')+'</p>';
  }
  async function noteFeedback(sb,id,target,valid) {
    const res=await sb.from('trader_tool_note_feedback').select('id,body,created_at').eq('note_id',id).order('created_at');
    if(!valid())return;
    if(res.error){target.textContent='Feedback kon niet geladen worden.';return;}
    target.innerHTML=(res.data||[]).map(f=>'<div class="aztl-feedback"><small>Educator · '+esc(new Date(f.created_at).toLocaleString('nl-NL'))+'</small><p class="aztl-pre">'+esc(f.body)+'</p></div>').join('')||'<p>Nog geen feedback. Gebruik Vernieuwen om nieuwe reacties op te halen.</p>';
  }
  async function renderWorkbench(root,t) {
    if(t.id==='trading-journal')return;
    const section=noteShell('Mijn werkblad · '+t.name);root.appendChild(section);
    const body=section.querySelector('.aztl-wbody');const valid=()=>section.isConnected;
    try {
      const sb=await toolClient();if(!sb)throw Error('Geen accountverbinding');
      const sess=await sb.auth.getSession();const user=sess.data&&sess.data.session&&sess.data.session.user;if(!user)throw Error('Log opnieuw in');
      let notes=[];
      async function list(){const r=await sb.from('trader_tool_notes').select('id,instrument,analysis,plan,sources,submitted_at,updated_at').eq('user_id',user.id).eq('tool_id',t.id).order('updated_at',{ascending:false}).limit(50);if(r.error)throw r.error;notes=r.data||[];}
      await list();if(!valid())return;
      body.removeAttribute('role');
      body.innerHTML='<p>Leg je eigen cijfers, analyse en conclusie vast. Dit werkt ook zonder automatische marktdata. Een concept blijft privé. Na versturen kunnen je toegewezen educator en Head of Education het lezen en reageren.</p>'+ 
        '<div class="aztl-row"><label>Eerder werkblad<select class="aztl-history"><option value="">Nieuw werkblad</option></select></label><button type="button" class="aztl-refresh">Vernieuwen</button></div>'+ 
        '<label>Instrument of onderwerp<input class="aztl-instrument" maxlength="120" placeholder="Bijvoorbeeld EUR/USD of mijn challengeplan"></label>'+ 
        '<label>Observaties en cijfers<textarea class="aztl-analysis" maxlength="12000" rows="5" placeholder="Welke cijfers gebruik je? Wat zie je en wat betekent dat?"></textarea></label>'+ 
        '<label>Conclusie en plan<textarea class="aztl-plan" maxlength="6000" rows="3" placeholder="Wat ga je doen, welk risico neem je en wanneer pas je je plan aan?"></textarea></label>'+ 
        '<label>Bronnen en peildatum<textarea class="aztl-sources" maxlength="2000" rows="2" placeholder="Bronlink, datum en of je cijfers zelf hebt ingevoerd"></textarea></label>'+ 
        '<div class="aztl-row"><button type="button" class="aztl-save">Concept opslaan</button><button type="button" class="aztl-submit">Ter review versturen</button><span class="aztl-save-status" role="status"></span></div><h3>Feedback</h3><div class="aztl-note-feedback"></div>';
      const $=s=>body.querySelector(s),fields=['instrument','analysis','plan','sources'];let current=null,busy=false;
      const message=m=>$('.aztl-save-status').textContent=m;
      function options(){const sel=$('.aztl-history'),value=sel.value;sel.innerHTML='<option value="">Nieuw werkblad</option>'+notes.map(n=>'<option value="'+esc(n.id)+'">'+esc(n.instrument||'Werkblad')+' · '+(n.submitted_at?'Verstuurd':'Concept')+' · '+esc(new Date(n.updated_at).toLocaleDateString('nl-NL'))+'</option>').join('');sel.value=value;}
      function draft(){return Object.fromEntries(fields.map(k=>[k,$('.aztl-'+k).value]));}
      function fill(n){current=n&&n.id||null;fields.forEach(k=>{$('.aztl-'+k).value=n&&n[k]||'';$('.aztl-'+k).disabled=!!(n&&n.submitted_at);});$('.aztl-save').disabled=$('.aztl-submit').disabled=!!(n&&n.submitted_at);message(n&&n.submitted_at?'Verstuurd. Maak voor een nieuwe analyse een nieuw werkblad.':'');if(current)noteFeedback(sb,current,$('.aztl-note-feedback'),valid);else $('.aztl-note-feedback').textContent='';}
      options();fill(noteDrafts[t.id]||null);
      fields.forEach(k=>$('.aztl-'+k).addEventListener('input',()=>{noteDrafts[t.id]=Object.assign({id:current},draft());}));
      $('.aztl-history').addEventListener('change',()=>{delete noteDrafts[t.id];fill(notes.find(n=>n.id===$('.aztl-history').value)||null);});
      $('.aztl-refresh').addEventListener('click',async()=>{try{await list();if(!valid())return;options();if(current)await noteFeedback(sb,current,$('.aztl-note-feedback'),valid);message('Bijgewerkt');}catch(e){message('Vernieuwen lukte niet. Probeer opnieuw.');}});
      async function save(submit){
        if(busy)return;const values=draft();if(submit&&(!values.instrument.trim()||!values.analysis.trim()||!values.plan.trim())){message('Vul onderwerp, observaties en conclusie in voordat je verstuurt.');return;}
        busy=true;$('.aztl-save').disabled=$('.aztl-submit').disabled=true;message('Opslaan…');
        const row=Object.assign({user_id:user.id,tool_id:t.id,updated_at:new Date().toISOString()},values);if(current)row.id=current;if(submit)row.submitted_at=new Date().toISOString();
        try{const r=await sb.from('trader_tool_notes').upsert(row,{onConflict:'id'}).select('id,instrument,analysis,plan,sources,submitted_at,updated_at').single();if(r.error)throw r.error;if(!valid())return;delete noteDrafts[t.id];current=r.data.id;notes=[r.data].concat(notes.filter(n=>n.id!==r.data.id));options();$('.aztl-history').value=r.data.id;fill(r.data);message(submit?'Verstuurd naar je educator. Feedback verschijnt hieronder.':'Concept opgeslagen in je account.');}
        catch(e){if(valid()){message('Niet opgeslagen. Je invoer staat nog in het formulier; probeer opnieuw.');$('.aztl-save').disabled=$('.aztl-submit').disabled=false;}}
        finally{busy=false;}
      }
      $('.aztl-save').addEventListener('click',()=>save(false));$('.aztl-submit').addEventListener('click',()=>save(true));
    } catch(e){if(valid())body.textContent='Werkbladen konden niet worden geladen. Open deze tool opnieuw om het te proberen.';}
  }
  async function renderToolReviews(root){
    if(!isStaff())return;
    const section=noteShell('Trader Tools · ingeleverde werkbladen');root.appendChild(section);const body=section.querySelector('.aztl-wbody');
    try{
      const sb=await toolClient();const res=await sb.from('trader_tool_notes').select('id,user_id,tool_id,instrument,analysis,plan,sources,submitted_at,updated_at').not('submitted_at','is',null).order('submitted_at',{ascending:false}).limit(100);if(res.error)throw res.error;if(!section.isConnected)return;
      const notes=res.data||[];const ids=[...new Set(notes.map(n=>n.user_id))];let names={};
      if(ids.length){const p=await sb.from('profiles').select('id,full_name').in('id',ids);if(p.error)throw p.error;names=Object.fromEntries((p.data||[]).map(p=>[p.id,p.full_name]));}
      if(!section.isConnected)return;
      body.removeAttribute('role');body.innerHTML='<p>Ingeleverde analyses van members binnen jouw toegang. Concepten blijven privé.</p><button type="button" class="aztl-review-refresh">Vernieuwen</button><div class="aztl-review-list"></div>';
      const list=body.querySelector('.aztl-review-list');
      list.innerHTML=notes.length?notes.map((n,i)=>'<details><summary>'+esc(names[n.user_id]||'Member')+' · '+esc((TOOLS.find(t=>t.id===n.tool_id)||{}).name||n.tool_id)+' · '+esc(n.instrument)+' · '+esc(new Date(n.submitted_at).toLocaleDateString('nl-NL'))+'</summary><div class="aztl-review-detail" data-note="'+i+'">'+noteMarkup(n)+'<h3>Feedback</h3><div class="aztl-note-feedback"></div><label>Reactie aan member<textarea maxlength="4000" rows="3"></textarea></label><button type="button" class="aztl-send-feedback">Feedback plaatsen</button><span role="status" class="aztl-review-status"></span></div></details>').join(''):'<p>Nog geen ingeleverde werkbladen.</p>';
      body.querySelector('.aztl-review-refresh').addEventListener('click',()=>{section.remove();renderToolReviews(root);});
      body.querySelectorAll('details').forEach(d=>d.addEventListener('toggle',()=>{if(d.open){const panel=d.querySelector('[data-note]');noteFeedback(sb,notes[+panel.dataset.note].id,panel.querySelector('.aztl-note-feedback'),()=>section.isConnected);}}));
      body.querySelectorAll('.aztl-send-feedback').forEach(button=>button.addEventListener('click',async()=>{
        const panel=button.closest('[data-note]'),textarea=panel.querySelector('textarea'),status=panel.querySelector('.aztl-review-status'),text=textarea.value.trim();if(!text){status.textContent='Schrijf eerst je feedback.';return;}
        button.disabled=true;status.textContent='Opslaan…';try{const r=await sb.from('trader_tool_note_feedback').insert({note_id:notes[+panel.dataset.note].id,body:text});if(r.error)throw r.error;textarea.value='';status.textContent='Opgeslagen. De member kan je feedback bij het werkblad lezen.';await noteFeedback(sb,notes[+panel.dataset.note].id,panel.querySelector('.aztl-note-feedback'),()=>section.isConnected);}catch(e){status.textContent='Feedback niet opgeslagen. Probeer opnieuw.';}finally{button.disabled=false;}
      }));
    }catch(e){if(section.isConnected)body.textContent='Werkbladen konden niet geladen worden. Open Trader Tools opnieuw om het te proberen.';}
  }

  // ---------- tekenen ----------
  function renderHub(root) {
    var groups = [];
    TOOLS.forEach(function (t, i) {
      var g = groups.filter(function (x) { return x.name === t.group; })[0];
      if (!g) { g = { name: t.group, items: [] }; groups.push(g); }
      g.items.push(i);
    });
    root.innerHTML =
      '<div class="page-head"><div class="eyebrow">Member Area · Trader Tools</div>' +
      '<h1 class="page-title">Trader Tools</h1>' +
      '<p class="page-sub">Tools om je trades te plannen, te analyseren en te evalueren. Ze rekenen voor je, maar geven geen advies.</p></div>' +
      '<div class="aztl-groups">' + groups.map(function (g) {
        return '<h2>' + esc(g.name) + '</h2><div class="aztl-grid">' + g.items.map(function (i) {
          var t = TOOLS[i];
          return '<button type="button" class="aztl-card" data-aztool="' + i + '"><span class="t">' + esc(t.tag) + '</span>' +
            '<span class="n">' + esc(t.name) + '</span><span class="d">' + esc(t.desc) + '</span><span class="o">Openen →</span></button>';
        }).join('') + '</div>';
      }).join('') + '</div>';
    renderToolReviews(root);
    root.querySelectorAll('[data-aztool]').forEach(function (b) {
      b.addEventListener('click', function () { openTool(+b.dataset.aztool); });
    });
  }

  // Elke tool wordt één keer opgebouwd en daarna bewaard (geparkeerd) als je weggaat. Zo blijven ingevulde
  // waarden staan en lopen lopende opvragingen (kalender, dagrecap) niet tegen een verdwenen pagina aan.
  var els = {};
  var park = null;
  function parkAll() {
    if (!park) {
      park = document.createElement('div');
      park.id = 'aztl-park';
      park.setAttribute('aria-hidden', 'true');
      park.style.display = 'none';
      document.body.appendChild(park);
    }
    Object.keys(els).forEach(function (k) { if (els[k].parentNode !== park) park.appendChild(els[k]); });
  }

  function renderTool(root, i) {
    var t = TOOLS[i];
    parkAll();
    root.innerHTML =
      '<div class="aztl-bar"><button type="button" class="aztl-back" id="aztl-back">← Alle Trader Tools</button><label class="aztl-switch">Ga naar <select aria-label="Kies een Trader Tool">'+TOOLS.map(function(x,n){return '<option value="'+n+'"'+(n===i?' selected':'')+'>'+esc(x.name)+'</option>';}).join('')+'</select></label></div>' +
      '<div class="aztl-tool" id="aztl-slot"></div>';
    root.querySelector('#aztl-back').addEventListener('click', function () { openTool(null); });
    root.querySelector('.aztl-switch select').addEventListener('change', function(e){openTool(+e.target.value);});
    var slot = root.querySelector('#aztl-slot');
    renderWorkbench(root,t);
    if (els[i]) { slot.appendChild(els[i]); els[i].dispatchEvent(new Event('azure:activate')); return; }
    var el = document.createElement('div');
    el.id = t.root;
    el.setAttribute('data-academy', '1');
    if (true) {
      el.setAttribute('data-supabase-url', SB_URL); el.setAttribute('data-supabase-key', SB_KEY);
      el.setAttribute('data-api-key','sb_publishable_MgsUWJj1rkiQTHnjst__Og_ouUsxMpc');
      el.setAttribute('data-api-grade', FN + 'grade'); el.setAttribute('data-api-market', FN + 'market'); el.setAttribute('data-api-recap', FN + 'recap');
    }
    Object.keys(t.attrs || {}).forEach(function (k) { el.setAttribute(k, t.attrs[k]); });
    el.textContent = 'Trader Tool wordt geladen…';
    els[i] = el;
    slot.appendChild(el);
    loadWidget(t, el);
  }

  // De tools gebruiken dezelfde Supabase-client als de academy: dezelfde login, geen tweede sessie die
  // tokens ververst, en uitloggen blijft iets van de academy zelf.
  function shareClient() {
    try {
      if (typeof w === 'undefined' || !w || !w.auth) return false;
      window.__azSb = window.__azSb || {};
      if (!window.__azSb[SB_URL]) window.__azSb[SB_URL] = Promise.resolve(w);
      return true;
    } catch (e) { return false; }
  }

  // Officiële gratis TradingView-weergave; geen poging om widgetdata uit te lezen.
  function addLiveMarket(el,t){
    if(!['kalender','stock-grader','cot-correlatie','dagrecap'].includes(t.id)||el.querySelector('.aztl-live-market'))return;
    const section=document.createElement('details');section.className='aztl-live-market';section.open=t.id==='kalender';
    const calendar=t.id==='kalender';
    section.innerHTML='<summary>'+(calendar?'Actuele economische kalender':'Actueel marktbeeld')+' · TradingView</summary><div class="aztl-live-slot"></div>';
    const hero=el.querySelector('.hero');if(hero)hero.insertAdjacentElement('afterend',section);else el.prepend(section);
    let loaded=false;
    function mount(){
      if(!section.open||loaded)return;loaded=true;
      const host=section.querySelector('.aztl-live-slot');const iframe=document.createElement('iframe');iframe.title=calendar?'TradingView economische kalender':'TradingView marktgrafiek';iframe.loading='lazy';iframe.style.cssText='width:100%;height:600px;border:0;display:block;border-radius:10px;background:white';iframe.setAttribute('sandbox','allow-scripts allow-popups allow-popups-to-escape-sandbox');
      const ticker=String(el.querySelector('#azg-ticker')?.value||'AAPL').trim().toUpperCase();const chartSymbol=/^[A-Z0-9.-]{1,15}$/.test(ticker)&&ticker!=='DEMO'?ticker:'NASDAQ:AAPL';
      const widget=calendar?'events':'advanced-chart';const options=calendar?{colorTheme:'light',isTransparent:false,locale:'en',countryFilter:'au,ca,cn,eu,fr,de,gb,jp,nz,ch,us',importanceFilter:'-1,0,1',width:'100%',height:550}:{autosize:true,symbol:t.id==='stock-grader'?chartSymbol:'OANDA:XAUUSD',interval:'60',timezone:'Europe/Amsterdam',theme:'light',style:'1',locale:'en',allow_symbol_change:true,calendar:false,hide_side_toolbar:false,support_host:'https://www.tradingview.com'};
      const settings=Object.assign({},options);delete settings.locale;
      iframe.src='https://www.tradingview-widget.com/embed-widget/'+widget+'/?locale=en#'+encodeURIComponent(JSON.stringify(settings));
      iframe.setAttribute('sandbox','allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox');
      host.appendChild(iframe);const credit=document.createElement('a');credit.href=calendar?'https://www.tradingview.com/economic-calendar/':'https://www.tradingview.com/';credit.target='_blank';credit.rel='noopener nofollow';credit.textContent=(calendar?'Economic Calendar':'Market chart')+' by TradingView';credit.style.cssText='display:block;margin-top:8px;color:#2962ff;font:12px Arial';host.appendChild(credit);
    }
    section.addEventListener('toggle',mount);el.addEventListener('azure:quote',()=>{if(t.id!=='stock-grader')return;section.querySelector('.aztl-live-slot').replaceChildren();loaded=false;mount();});mount();
  }

  // Het journal gebruikt de sessie van de academy: zelfde client, zelfde gebruiker.
  // Zonder login blijft het journal lokaal in deze browser.
  async function prepareWidget(t) {
    if (t.id !== 'trading-journal') return;
    try {
      var sb = await toolClient();
      var u = await sb.auth.getUser();
      var user = u && u.data && u.data.user;
      if (user) window.AZ_JOURNAL = { sb: sb, userId: user.id, email: user.email || null };
    } catch (e) { /* lokaal blijven werken */ }
  }

  function loadWidget(t, el) {
    shareClient();
    if (loaded[t.script]) { window.dispatchEvent(new Event('mercury:load')); return; }
    loaded[t.script] = true;
    var s = document.createElement('script');
    s.src = BASE + t.script + '?v=20261201-nl-1';
    s.defer = true;
    s.onload = function(){ addLiveMarket(el,t); };
    s.onerror = function () {
      loaded[t.script] = false;
      delete els[TOOLS.indexOf(t)];
      el.textContent = 'Deze tool kon niet laden. ';
      var retry=document.createElement('button');retry.type='button';retry.textContent='Opnieuw proberen';retry.addEventListener('click',function(){openTool(TOOLS.indexOf(t));});el.appendChild(retry);
    };
    prepareWidget(t).then(function () { document.body.appendChild(s); });
  }

  function draw() {
    var root = document.getElementById('app-root');
    if (!root) return;
    if (typeof renderNav === 'function') renderNav();
    root.classList.remove('fade-page'); void root.offsetWidth; root.classList.add('fade-page');
    if (view == null) { parkAll(); renderHub(root); } else renderTool(root, view);
  }

  function openTool(i) {
    view = i;
    var s = st();
    if (s && !onToolsPage()) {
      if (typeof navigate === 'function') { navigate(myPage()); return; }
      s.page = myPage();
    }
    draw();
    if (typeof scrollAcademyToTop === 'function') scrollAcademyToTop();
  }
  // Links tussen tools (calculator → journal, grader → calculator) blijven binnen de academy.
  window.azTool = function (i) { openTool(i); };

  // ---------- vensters op de juiste plek ----------
  // De academy draait in een hoge iframe die meegroeit met de pagina. Een venster (trade loggen, presentatie)
  // komt dan midden in die iframe en mogelijk buiten beeld. Net als de academy zelf (visibleSlice) zetten we
  // vensters van de tools in het deel van de iframe dat de member nu ziet.
  function visibleSlice() {
    var top = 0, bottom = window.innerHeight, offset = 0, cur = window;
    try {
      while (cur.parent !== cur) {
        var fr = cur.frameElement; if (!fr) break;
        offset += fr.getBoundingClientRect().top; cur = cur.parent;
        var vv = cur.visualViewport, start = vv ? vv.offsetTop : 0, h = vv ? vv.height : cur.innerHeight;
        top = Math.max(top, start - offset); bottom = Math.min(bottom, start + h - offset);
      }
    } catch (e) {}
    return { top: Math.max(0, top), height: Math.max(160, bottom - top) };
  }
  function placeOverlays() {
    if (window.parent === window) return false;
    var s = visibleSlice(), any = false;
    Array.prototype.forEach.call(document.querySelectorAll('#aztl-slot dialog[open], #aztl-park dialog[open]'), function (d) {
      any = true;
      d.style.position = 'fixed'; d.style.top = (s.top + 12) + 'px'; d.style.bottom = 'auto';
      d.style.marginTop = '0'; d.style.marginBottom = '0'; d.style.maxHeight = Math.max(160, s.height - 24) + 'px';
    });
    var live = document.querySelector('#azgl .live');
    if (live && !live.classList.contains('hide')) {
      any = true;
      live.style.top = s.top + 'px'; live.style.bottom = 'auto'; live.style.height = s.height + 'px';
    }
    return any;
  }
  var placing = false;
  function watchOverlays() {
    if (placing) return; placing = true;
    var tick = function () {
      if (placeOverlays()) requestAnimationFrame(tick); else placing = false;
    };
    requestAnimationFrame(tick);
  }
  function startOverlayWatch() {
    if (window.parent === window || !window.MutationObserver) return;
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var t = list[i].target;
        if (t.tagName === 'DIALOG' || (t.classList && t.classList.contains('live'))) { watchOverlays(); return; }
      }
    }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['open', 'class'] });
  }

  // ---------- inhaken ----------
  function hook() {
    if (typeof window.renderAll !== 'function' || window.renderAll.__azTools) return;
    var prior = window.renderAll;
    var wrapped = function () {
      if (onToolsPage()) return draw();
      view = null;
      parkAll();
      return prior.apply(this, arguments);
    };
    wrapped.__azTools = true;
    window.renderAll = wrapped;
  }

  // In de academy-frame (about:srcdoc) mag een tool de adresbalk niet aanpassen; de stock grader doet dat
  // (?t=AAPL om een link te kunnen delen). Zonder deze vangnet stopt de grader halverwege.
  function guardHistory() {
    if (location.protocol !== 'about:' || history.__azSafe) return;
    ['pushState', 'replaceState'].forEach(function (k) {
      var orig = history[k];
      history[k] = function () { try { return orig.apply(history, arguments); } catch (e) { return undefined; } };
    });
    history.__azSafe = true;
  }

  function loadToolCss() {
    if (document.getElementById('aztt-nl-css')) return;
    var l = document.createElement('link'); l.id = 'aztt-nl-css'; l.rel = 'stylesheet'; l.href = CSS_URL;
    document.head.appendChild(l);
  }

  function start() {
    guardHistory();
    try { if (typeof w !== 'undefined' && w.auth) { var actor; w.auth.onAuthStateChange(function (event,session) { var next=session&&session.user&&session.user.id||null; if (actor!==undefined&&actor!==next) { noteDrafts={};location.reload(); } actor=next; }); } } catch(e) {}
    addNav();
    addCss();
    loadToolCss();
    hook();
    startOverlayWatch();
    // Menu direct bijwerken als de academy al getekend is.
    try { if (typeof renderNav === 'function' && document.getElementById('app-nav') && st() && st().session) renderNav(); } catch (e) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // academy.js kan renderAll later nog omwikkelen; blijf zelf de buitenste laag.
  setTimeout(hook, 0); setTimeout(hook, 1500);
})();
