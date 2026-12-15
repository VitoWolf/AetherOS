(function () {
  'use strict';
  const ORIGINAL = /* BUILD:WALLPAPER_JSON */;
  const moodData = {
    prism: {name:'Prism', note:['Luce morbida. Spazio alle idee.','Soft light. Room for ideas.']},
    aurora: {name:'Aurora', note:['Un respiro nuovo, tra acqua e luce.','A fresh breath, between water and light.']},
    nocturne: {name:'Nocturne', note:['Il lato tranquillo della notte.','The quiet side of the night.']},
    solstice: {name:'Solstice', note:['Il calore di un nuovo orizzonte.','The warmth of a new horizon.']}
  };
  // Palette transforms operate on our bundled SVG only. No user SVG is parsed.
  const palettes = {
    aurora: {'#b6c8ed':'#bad7db','#ebdcec':'#d6e8dd','#d5e8ff':'#b9dbe2','#6c7ad9':'#4d9b95','#303f9b':'#295966','#337bcc':'#3e8b99','#163e88':'#225666','#bcb1ef':'#aad4c8','#f5d1f6':'#dcf2d9','#83b7e9':'#82c7bc','#859bda':'#72a5ab','#826ab1':'#5f9394','#d994b8':'#87b1a0','#f6cfca':'#d5e1c4'},
    nocturne: {'#b6c8ed':'#13192e','#ebdcec':'#2d2344','#d5e8ff':'#172a43','#fff5da':'#8c8abc','#f9decf':'#5c5780','#f5d1f6':'#aa7eab','#bcb1ef':'#645887','#6c7ad9':'#363b79','#303f9b':'#111c42','#d0e9fb':'#829cbd','#83b7e9':'#435c83','#337bcc':'#203d66','#163e88':'#0d1b32','#e1f4ff':'#839db5','#c6e1f4':'#5c7093','#88badd':'#40516e','#3376b8':'#1c344f','#ffebd4':'#d3aab7','#efdaf5':'#8e77a8','#c5bfef':'#645b8a','#859bda':'#354c79','#fff1dc':'#c6a9b5','#f6cfca':'#9a759c','#d994b8':'#5c456e','#826ab1':'#302843','#fff8e9':'#ada1c1'},
    solstice: {'#b6c8ed':'#efd0b5','#ebdcec':'#f1d5d4','#d5e8ff':'#ebd1dd','#6c7ad9':'#b97d9c','#303f9b':'#724866','#337bcc':'#ab789e','#163e88':'#6d4e7a','#bcb1ef':'#e1acbc','#83b7e9':'#cca5c0','#88badd':'#c9a9ba','#3376b8':'#9b7897','#859bda':'#b88c9f','#826ab1':'#925e8d','#d994b8':'#cf8e99','#c5bfef':'#deb4cb'}
  };
  let language='it', mood='prism', automatic=false, initialized=false, busy=false;
  const $=id=>document.getElementById(id);
  const tr=(it,en)=>language==='en'?en:it;
  function svgFor(id) {
    if (!moodData[id]) id='prism';
    const palette=palettes[id]||{};
    return ORIGINAL.replace(/#[a-fA-F0-9]{6}/g, color=>palette[color.toLowerCase()]||color);
  }
  const dataUrl=id=>'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svgFor(id));
  function setStatus(it,en){$('studio-status').textContent=tr(it,en);}
  function hourMood(hour){return hour<6||hour>=21?'nocturne':hour<11?'prism':hour<17?'aurora':'solstice';}
  function render(){
    const data=moodData[mood];
    $('studio-wallpaper').src=dataUrl(mood);
    $('studio-wallpaper').alt=tr('Sfondo originale Prism, atmosfera ','Original Prism wallpaper, mood ')+data.name;
    $('studio-canvas').dataset.mood=mood;
    $('studio-mood-name').textContent=data.name;
    $('studio-mood-note').textContent=data.note[language==='en'?1:0];
    document.querySelectorAll('[data-studio-mood]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.studioMood===mood)));
    $('studio-auto').setAttribute('aria-pressed',String(automatic));
  }
  function setMood(id,user){if(!moodData[id])return;if(user)automatic=false;mood=id;render();}
  function save(blob,filename){const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);}
  async function downloadPNG(){
    if(busy)return;busy=true;const button=$('studio-png');button.disabled=true;button.setAttribute('aria-busy','true');
    const selected=mood;
    setStatus('Preparo lo sfondo 4K sul tuo dispositivo…','Preparing the 4K wallpaper on your device…');
    try{
      const img=new Image();img.src=dataUrl(selected);await img.decode();
      const canvas=document.createElement('canvas');canvas.width=3840;canvas.height=2160;
      const ctx=canvas.getContext('2d');if(!ctx)throw new Error('Canvas unavailable');ctx.drawImage(img,0,0,3840,2160);
      const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
      if(!blob)throw new Error('PNG unavailable');
      save(blob,'Aether-'+moodData[selected].name+'-3840x2160.png');
      canvas.width=1;canvas.height=1;
      setStatus('Sfondo pronto. Il download è stato avviato.','Wallpaper ready. The download has started.');
    }catch(_){setStatus('Il browser non ha creato il PNG. Puoi usare il formato SVG.','The browser could not create the PNG. You can use SVG format.');}
    finally{busy=false;button.disabled=false;button.removeAttribute('aria-busy');}
  }
  function apply(){
    const detail={id:mood,url:dataUrl(mood),name:moodData[mood].name};
    if(window.AetherDesktop&&window.AetherDesktop.setWallpaper)window.AetherDesktop.setWallpaper(detail);
    else document.dispatchEvent(new CustomEvent('aether-wallpaper',{detail}));
    $('experience').scrollIntoView({behavior:document.documentElement.dataset.motion==='off'?'auto':'smooth',block:'start'});
    setStatus('Atmosfera applicata alla demo.','Mood applied to the demo.');
  }
  function setLanguage(next){language=next==='en'?'en':'it';if(initialized){render();if(!busy)$('studio-status').textContent='';}}
  function init(options){language=options&&options.language==='en'?'en':'it';if(initialized)return;initialized=true;
    document.querySelectorAll('[data-studio-mood]').forEach(button=>button.addEventListener('click',()=>setMood(button.dataset.studioMood,true)));
    $('studio-auto').addEventListener('click',()=>{automatic=!automatic;if(automatic)mood=hourMood(new Date().getHours());render();setStatus(automatic?'Atmosfera scelta secondo l’ora locale. Si aggiorna quando torni sulla pagina.':'Scelta manuale attiva.',automatic?'Mood selected using local time. It refreshes when you return to this page.':'Manual selection active.');});
    document.addEventListener('visibilitychange',()=>{if(!document.hidden&&automatic)setMood(hourMood(new Date().getHours()));});
    $('studio-png').addEventListener('click',downloadPNG);
    $('studio-svg').addEventListener('click',()=>{save(new Blob([svgFor(mood)],{type:'image/svg+xml;charset=utf-8'}),'Aether-'+moodData[mood].name+'.svg');setStatus('Download SVG avviato.','SVG download started.');});
    $('studio-apply').addEventListener('click',apply);
    document.addEventListener('aether-wallpaper-request',event=>{const id=event.detail&&event.detail.id;if(!moodData[id])return;setMood(id,true);if(window.AetherDesktop&&window.AetherDesktop.setWallpaper)window.AetherDesktop.setWallpaper({id,url:dataUrl(id),name:moodData[id].name});});
    render();
  }
  window.AetherStudio=Object.freeze({init,setLanguage,setMood});
})();
