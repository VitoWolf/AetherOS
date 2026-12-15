(function(){
  'use strict';
  const entries = /* BUILD:GALLERY_JSON */;
  let language='it',initialized=false,active=0,returnFocus=null;
  const $=id=>document.getElementById(id);
  const tr=(it,en)=>language==='en'?en:it;
  function render(){
    const host=$('native-gallery');host.replaceChildren();
    entries.forEach((entry,index)=>{
      const card=document.createElement('button');card.type='button';card.className='native-gallery-item';
      const art=document.createElement('div');art.className='native-gallery-art';
      const img=document.createElement('img');img.src=entry.image;img.width=1024;img.height=768;img.loading='lazy';img.decoding='async';img.alt=entry.alt[language==='en'?1:0];art.append(img);
      const copy=document.createElement('div');copy.className='native-gallery-copy';
      const label=document.createElement('span');label.textContent=entry.app;
      const title=document.createElement('strong');title.textContent=entry.title[language==='en'?1:0];
      const text=document.createElement('p');text.textContent=entry.caption[language==='en'?1:0];
      copy.append(label,title,text);card.append(art,copy);card.setAttribute('aria-label',tr('Ingrandisci ','Enlarge ')+entry.app);card.addEventListener('click',()=>open(index));host.append(card);
    });
    if(entries[0]&&entries[0].source)$('gallery-evidence-link').href=entries[0].source;
    if($('gallery-dialog').open)paint();
  }
  function paint(){const e=entries[active];if(!e)return;$('gallery-full').src=e.image;$('gallery-full').alt=e.alt[language==='en'?1:0];$('gallery-dialog-title').textContent=e.app;$('gallery-dialog-count').textContent=(active+1)+' / '+entries.length;$('gallery-dialog-caption').textContent=e.caption[language==='en'?1:0];}
  function open(index){if(!entries.length)return;active=(index+entries.length)%entries.length;returnFocus=document.activeElement;paint();$('gallery-dialog').showModal();$('gallery-close').focus({preventScroll:true});}
  function change(step){active=(active+step+entries.length)%entries.length;paint();}
  function setLanguage(next){language=next==='en'?'en':'it';if(initialized)render();}
  function init(options){language=options&&options.language==='en'?'en':'it';if(initialized)return;initialized=true;
    $('gallery-close').addEventListener('click',()=>$('gallery-dialog').close());$('gallery-prev').addEventListener('click',()=>change(-1));$('gallery-next').addEventListener('click',()=>change(1));
    $('gallery-dialog').addEventListener('keydown',event=>{if(event.key==='ArrowRight'){event.preventDefault();change(1);}if(event.key==='ArrowLeft'){event.preventDefault();change(-1);}});
    $('gallery-dialog').addEventListener('close',()=>{if(returnFocus&&returnFocus.isConnected)returnFocus.focus({preventScroll:true});});
    $('gallery-dialog').addEventListener('click',event=>{if(event.target!==$('gallery-dialog'))return;const r=$('gallery-dialog').getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)$('gallery-dialog').close();});
    render();
  }
  window.AetherGallery=Object.freeze({init,setLanguage,open});
})();
