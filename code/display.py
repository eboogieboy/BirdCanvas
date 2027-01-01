from html import escape
from art_style_rotation import FEATURES, WILDCARD
from ipaddress import IPv4Address
from pathlib import Path
import subprocess

from artwork_store import migrate_legacy_artwork
from gallery_library import build_library
from paths import OUTPUT_DIR


def birdnet_tailscale_host() -> str:
    try:
        result = subprocess.run(
            ["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=2, check=True
        )
        return str(IPv4Address(result.stdout.strip()))
    except (OSError, subprocess.SubprocessError, ValueError):
        return "birdcanvas"


def build_display_page() -> None:
    migrate_legacy_artwork()
    build_library()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "index.html").write_text(DISPLAY_HTML, encoding="utf-8")
    control_dir = OUTPUT_DIR / "control"
    control_dir.mkdir(parents=True, exist_ok=True)
    release = (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()
    options = f'<option value="{escape(WILDCARD)}">Creative wildcard — invent a scene</option>'
    options += "".join(
        f'<optgroup label="{escape(group)}">' +
        "".join(f'<option value="{escape(name)}">{escape(name)}</option>' for name, _ in entries) +
        "</optgroup>" for group, entries in FEATURES.items()
    )
    html = CONTROL_HTML.replace("__FEATURE_OPTIONS__", options)
    html = html.replace("__BIRDCANVAS_VERSION__", release)
    html = html.replace("__BIRDNET_TAILSCALE_HOST__", birdnet_tailscale_host())
    html = html.replace("</body>", "<script>" + Path(__file__).with_name("almanac.js").read_text(encoding="utf-8") + "</script></body>")
    (control_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Dumb display page saved to output/index.html")
    print("✓ Phone control page saved to output/control/index.html")
    print("✓ Gallery library remains at output/gallery/index.html")


DISPLAY_HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GalleryOS</title>
<style>
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}
body{position:relative}
.artwork-layer{position:absolute;inset:0;z-index:1;width:100%;height:100%;object-fit:contain;opacity:0;transition:opacity 1.1s cubic-bezier(.4,0,.2,1);will-change:opacity;backface-visibility:hidden}
.artwork-layer.visible{opacity:1}
#message{position:absolute;inset:0;display:grid;place-items:center;color:#aaa;font-family:Arial,sans-serif;text-align:center;padding:24px}
#reveal{position:absolute;inset:0;z-index:5;display:flex;align-items:center;justify-content:center;background:rgba(5,5,5,.985);color:#f5f1e8;font-family:Arial,sans-serif;text-align:center;opacity:0;pointer-events:none;transition:opacity 1.1s cubic-bezier(.4,0,.2,1),background-color 1.25s ease}
#reveal.visible{opacity:1}
#reveal.receding{background:rgba(5,5,5,0)}
#reveal.compact .reveal-inner{max-width:min(74vw,820px)}
#reveal.compact .reveal-kicker{margin-bottom:20px}
#reveal.compact .reveal-title{font-size:clamp(34px,4.7vw,72px)}
#reveal.compact .reveal-date,#reveal.compact .reveal-collection,#reveal.compact .reveal-birds{display:none}
.reveal-inner{max-width:min(80vw,980px);padding:56px;opacity:0;transform:translateY(12px);transition:opacity .9s ease,transform 1.15s cubic-bezier(.22,1,.36,1)}
#reveal.visible .reveal-inner{opacity:1;transform:translateY(0)}
#reveal.receding .reveal-inner{opacity:0;transform:translateY(-8px)}
.reveal-kicker{font-size:clamp(12px,1.25vw,19px);font-weight:600;letter-spacing:.36em;text-transform:uppercase;opacity:.62;margin-bottom:30px}
.reveal-title{font-family:Georgia,'Times New Roman',serif;font-size:clamp(38px,5.5vw,88px);font-weight:400;line-height:1.04;letter-spacing:-.018em;margin:0}
.reveal-date{font-size:clamp(15px,1.75vw,27px);margin-top:26px;opacity:.72}
.reveal-collection{font-family:Georgia,'Times New Roman',serif;font-size:clamp(15px,1.55vw,23px);font-style:italic;margin-top:13px;letter-spacing:.025em;opacity:.58}
.reveal-birds{max-width:800px;margin:32px auto 0;font-size:clamp(14px,1.5vw,23px);line-height:1.65;letter-spacing:.025em;opacity:.78}
.reveal-birds:empty{display:none}
#sleep-cover{position:absolute;inset:0;background:#000;opacity:0;pointer-events:none;transition:opacity .7s ease;z-index:10}body.screen-off #sleep-cover{opacity:1}
</style>
</head>
<body>
<img id="layer-a" class="artwork-layer" alt="">
<img id="layer-b" class="artwork-layer" alt="">
<div id="message">Loading GalleryOS…</div><div id="reveal"><div class="reveal-inner"><div id="reveal-kicker" class="reveal-kicker">Now Exhibiting</div><h1 id="reveal-title" class="reveal-title"></h1><div id="reveal-date" class="reveal-date"></div><div id="reveal-collection" class="reveal-collection"></div><div id="reveal-birds" class="reveal-birds"></div></div></div><div id="sleep-cover"></div>
<script>
const layers=[document.querySelector('#layer-a'),document.querySelector('#layer-b')];
const message=document.querySelector('#message');
const reveal=document.querySelector('#reveal');
const revealKicker=document.querySelector('#reveal-kicker');
const revealTitle=document.querySelector('#reveal-title');
const revealDate=document.querySelector('#reveal-date');
const revealCollection=document.querySelector('#reveal-collection');
const revealBirds=document.querySelector('#reveal-birds');
let visibleIndex=0;
let displayedKey=null;
let switching=false;
let pollTimer=null;
let consecutiveFailures=0;
let lastStatus=null;

function artworkKey(artwork){
  return `${artwork.id}|${artwork.image_url}|${artwork.display_revision||''}`;
}

function imageUrl(artwork){
  const separator=artwork.image_url.includes('?')?'&':'?';
  return `${artwork.image_url}${separator}v=${encodeURIComponent(artwork.display_revision||Date.now())}`;
}

function revealDateLabel(artwork){
  const value=artwork.observation_date||artwork.created_at;
  if(!value)return '';
  const date=new Date(`${String(value).slice(0,10)}T12:00:00`);
  return Number.isNaN(date.getTime())?'':date.toLocaleDateString([], {day:'numeric',month:'long',year:'numeric'});
}

function prepareReveal(artwork){
  const exhibition=artwork.exhibition||{};
  const isBirdCanvas=artwork.collection==='birdcanvas';
  reveal.classList.toggle('compact',!isBirdCanvas);
  revealKicker.textContent=isBirdCanvas?'Now Exhibiting':'Now Showing';
  revealTitle.textContent=artwork.title||'GalleryOS';
  revealDate.textContent=revealDateLabel(artwork);
  revealCollection.textContent=exhibition.collection||artwork.creative_collection||(isBirdCanvas?'BirdCanvas Collection':'GalleryOS Collection');
  const birds=Array.isArray(artwork.species)?artwork.species.filter(Boolean):[];
  revealBirds.textContent=isBirdCanvas&&birds.length?birds.join(' · '):'';
  return {isBirdCanvas};
}

async function switchArtwork(artwork){
  const key=artworkKey(artwork);
  if(key===displayedKey||switching)return;

  switching=true;
  const nextIndex=1-visibleIndex;
  const nextLayer=layers[nextIndex];
  const currentLayer=layers[visibleIndex];
  const preload=new Image();
  const settings=(lastStatus&&lastStatus.display_settings)||{};
  const duration=Math.max(0,Number(settings.transition_seconds??1.1));
  const transition=settings.transition||'fade';

  nextLayer.style.transitionDuration=`${duration}s`;
  currentLayer.style.transitionDuration=`${duration}s`;

  const timeout=window.setTimeout(()=>{
    preload.src='';
    switching=false;
    consecutiveFailures+=1;
    console.error('Artwork load timed out:',artwork.image_url);
  },20000);

  preload.onload=()=>{
    window.clearTimeout(timeout);
    nextLayer.src=preload.src;
    nextLayer.alt=artwork.title||'GalleryOS artwork';

    requestAnimationFrame(()=>{
      message.style.display='none';

      const finish=()=>{
        reveal.classList.remove('visible','receding');
        currentLayer.classList.remove('visible');
        currentLayer.removeAttribute('src');
        visibleIndex=nextIndex;
        displayedKey=key;
        document.title=artwork.title||'GalleryOS';
        switching=false;
        consecutiveFailures=0;
      };

      if(transition==='cut'||duration===0){
        currentLayer.classList.remove('visible');
        nextLayer.classList.add('visible');
        finish();
        return;
      }

      const revealMode=prepareReveal(artwork);
      const revealDuration=revealMode.isBirdCanvas?duration:Math.min(duration,.65);
      reveal.style.transitionDuration=`${revealDuration}s`;
      currentLayer.classList.remove('visible');
      reveal.classList.add('visible');

      const revealHold=revealMode.isBirdCanvas?3000:1100;
      window.setTimeout(()=>{
        nextLayer.classList.add('visible');
        reveal.classList.add('receding');
        const dissolveMs=revealMode.isBirdCanvas?Math.max(1250,Math.ceil(duration*1000)+120):Math.max(700,Math.ceil(revealDuration*1000)+80);
        window.setTimeout(finish,dissolveMs);
      },Math.ceil(duration*1000)+revealHold);
    });
  };

  preload.onerror=()=>{
    window.clearTimeout(timeout);
    console.error('Artwork could not be loaded:',artwork.image_url);
    consecutiveFailures+=1;
    switching=false;
  };

  preload.decoding='async';
  preload.src=imageUrl(artwork);
}

function applyDisplaySettings(status){
  const settings=status.display_settings||{};
  lastStatus=status;
  document.body.classList.toggle('screen-off',status.screen_on===false);

  const backgrounds={
    black:'#000000',
    soft_black:'#101010',
    white:'#ffffff'
  };
  document.documentElement.style.background=backgrounds[settings.background]||'#000000';
  document.body.style.background=backgrounds[settings.background]||'#000000';

  const fit=settings.fit_mode||'contain';
  const rotation=Number(settings.rotation||0);
  const duration=Math.max(0,Number(settings.transition_seconds??1.1));

  for(const layer of layers){
    layer.style.objectFit=fit;
    layer.style.transitionDuration=`${duration}s`;

    if(rotation===90){
      layer.style.inset='auto';layer.style.left='50%';layer.style.top='50%';
      layer.style.width='100vh';layer.style.height='100vw';
      layer.style.transform='translate(-50%,-50%) rotate(90deg)';
    }else if(rotation===270){
      layer.style.inset='auto';layer.style.left='50%';layer.style.top='50%';
      layer.style.width='100vh';layer.style.height='100vw';
      layer.style.transform='translate(-50%,-50%) rotate(-90deg)';
    }else{
      layer.style.inset='0';layer.style.left='';layer.style.top='';
      layer.style.width='100%';layer.style.height='100%';layer.style.transform='none';
    }
  }

  const pollSeconds=Math.max(2,Number(settings.poll_seconds||5));
  scheduleNextPoll(pollSeconds*1000);
}

function scheduleNextPoll(delay){
  if(pollTimer)window.clearTimeout(pollTimer);
  pollTimer=window.setTimeout(refreshDisplay,delay);
}

async function refreshDisplay(){
  try{
    const response=await fetch('/api/display',{cache:'no-store'});
    if(!response.ok)throw new Error('Status request failed');
    const status=await response.json();
    applyDisplaySettings(status);
    const artwork=status.artwork;
    if(!artwork){
      if(!displayedKey){
        message.style.display='grid';
        message.textContent='No artwork is available.';
      }
      return;
    }
    await switchArtwork(artwork);
  }catch(error){
    console.error(error);
    consecutiveFailures+=1;
    const delay=Math.min(30000,5000*Math.max(1,consecutiveFailures));
    scheduleNextPoll(delay);
  }
}

document.addEventListener('visibilitychange',()=>{
  if(!document.hidden)refreshDisplay();
});
window.addEventListener('online',refreshDisplay);
refreshDisplay();
</script>
</body>
</html>'''


CONTROL_HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f2efe8">
<title>BirdCanvas Gallery</title>
<style>
:root{--paper:#f2efe8;--card:#fbfaf7;--ink:#1e2522;--muted:#6e746f;--line:#ddd8cf;--accent:#344b43;--soft:#e5e9e4;--danger:#8b3d3d;--shadow:0 12px 34px rgba(33,38,35,.09);font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);background:var(--paper)}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--paper);color:var(--ink)}button,input,select{font:inherit}button{cursor:pointer}.hidden{display:none!important}.app{width:min(900px,100%);margin:0 auto;padding:env(safe-area-inset-top) 18px calc(96px + env(safe-area-inset-bottom))}.topbar{display:flex;align-items:center;justify-content:space-between;padding:22px 2px 14px}.brand{font:700 28px/1 Georgia,serif}.version{font-size:12px;color:var(--muted)}.panel{display:none}.panel.active{display:block}.card{background:var(--card);border:1px solid var(--line);border-radius:24px;box-shadow:var(--shadow);overflow:hidden}.home-overview{display:grid;gap:18px;align-items:start}.home-status{display:grid;gap:18px}.home-status .section{margin-top:0}.hero{position:relative;width:min(82vw,340px);aspect-ratio:9/16;min-height:0;margin:0 auto;background:#202522}.hero img{width:100%;height:100%;object-fit:cover;display:block}.hero-gradient{position:absolute;inset:35% 0 0;background:linear-gradient(transparent,rgba(8,12,10,.82))}.hero-label{position:absolute;left:22px;right:22px;bottom:22px;color:#fff}.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:11px;font-weight:800}.hero h1{margin:7px 0 4px;font:700 34px/1.05 Georgia,serif}.hero p{margin:0;color:rgba(255,255,255,.78)}.hero-empty{height:100%;min-height:0;display:grid;place-items:center;color:#bfc4c0;padding:24px;text-align:center}.section{margin-top:18px}.section h2{font:700 22px/1.1 Georgia,serif;margin:0 0 12px}.mode-row,.quick-grid,.stats{display:grid;gap:12px}.mode-row{grid-template-columns:1fr auto;align-items:center;padding:16px 18px}.pill{display:inline-flex;align-items:center;gap:8px;font-weight:700}.dot{width:9px;height:9px;border-radius:50%;background:#64816f}.subtle{color:var(--muted);font-size:13px;margin-top:3px}.quick-grid{grid-template-columns:1fr 1fr}.quick{border:1px solid var(--line);background:var(--card);border-radius:18px;padding:18px;text-align:left;color:var(--ink)}.quick strong{display:block;font-size:17px;margin-bottom:4px}.quick span{color:var(--muted);font-size:13px}.btn{border:0;border-radius:14px;background:var(--accent);color:#fff;padding:13px 16px;font-weight:800}.btn.secondary{background:var(--soft);color:var(--ink)}.btn.danger{background:var(--danger)}.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}.form-card{padding:18px}.field{display:grid;gap:7px;margin-bottom:14px}.field label{font-weight:750;font-size:14px}.field input,.field select{width:100%;padding:13px;border:1px solid var(--line);border-radius:13px;background:#fff;color:var(--ink)}.status{min-height:22px;color:var(--muted);margin-top:10px}.upload-preview{width:min(100%,320px);aspect-ratio:9/16;margin:0 auto;border:1px dashed #bdb8af;border-radius:18px;display:grid;place-items:center;overflow:hidden;background:#eeeae2;color:var(--muted);text-align:center}.upload-preview img{width:100%;height:100%;object-fit:contain;background:#151515}.toolbar{display:grid;gap:10px;margin-bottom:14px}.search{display:flex;gap:8px}.search input{flex:1;padding:13px 14px;border:1px solid var(--line);border-radius:14px;background:#fff}.chips{display:flex;gap:8px;overflow:auto;padding-bottom:2px}.chip{white-space:nowrap;border:1px solid var(--line);background:var(--card);color:var(--ink);padding:9px 13px;border-radius:999px}.chip.active{background:var(--accent);color:#fff;border-color:var(--accent)}.library-summary{display:flex;justify-content:space-between;color:var(--muted);font-size:13px;margin:6px 2px 12px}.art-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.art-tile{padding:0;border:1px solid var(--line);border-radius:18px;background:var(--card);overflow:hidden;text-align:left;color:var(--ink);box-shadow:0 6px 20px rgba(33,38,35,.05)}.art-tile img{width:100%;aspect-ratio:9/16;object-fit:cover;background:#171717;display:block}.tile-body{padding:11px}.tile-title{font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tile-meta{font-size:12px;color:var(--muted);margin-top:3px}.fav{color:#9a7730}.empty{padding:28px;text-align:center;color:var(--muted);background:var(--card);border-radius:18px;border:1px solid var(--line)}.schedule-row{padding:15px 0;border-bottom:1px solid var(--line)}.schedule-row:last-child{border:0}.schedule-row p{color:var(--muted);margin:5px 0 10px}.bottom-nav{position:fixed;left:50%;bottom:0;transform:translateX(-50%);width:min(820px,100%);display:grid;grid-template-columns:repeat(5,1fr);background:rgba(251,250,247,.96);border-top:1px solid var(--line);backdrop-filter:blur(14px);padding:8px 8px calc(8px + env(safe-area-inset-bottom));z-index:20}.nav{border:0;background:transparent;color:var(--muted);padding:8px 3px;font-size:12px}.nav strong{display:block;font-size:20px;line-height:1.1}.nav.active{color:var(--accent);font-weight:800}.modal{position:fixed;inset:0;background:rgba(20,24,22,.62);z-index:50;display:grid;align-items:end}.sheet{background:var(--paper);max-height:92vh;overflow:auto;border-radius:28px 28px 0 0;padding:16px 18px calc(24px + env(safe-area-inset-bottom));box-shadow:0 -18px 50px rgba(0,0,0,.2)}.sheet-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}.close{border:0;background:var(--soft);width:38px;height:38px;border-radius:50%}.detail-img{width:min(100%,360px);aspect-ratio:9/16;max-height:70vh;object-fit:contain;background:#151515;border-radius:18px;display:block;margin:0 auto}.detail-title{font:700 28px/1.1 Georgia,serif;margin:16px 0 5px}.detail-meta{color:var(--muted);margin:0 0 14px}.species{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:16px}.species span{background:var(--soft);padding:7px 10px;border-radius:999px;font-size:13px}.action-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.action-grid .btn{width:100%}.rename-row{display:flex;gap:8px;margin:12px 0}.rename-row input{flex:1;padding:12px;border-radius:12px;border:1px solid var(--line)}.journal-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin-bottom:14px}.journal-head p{margin:5px 0 0;color:var(--muted)}.journal-month{margin:22px 0 10px;font:700 21px/1.1 Georgia,serif}.journal-list{display:grid;gap:12px}.journal-entry{display:grid;grid-template-columns:78px 1fr;gap:14px;align-items:center;border:1px solid var(--line);background:var(--card);border-radius:18px;padding:10px;text-align:left;color:var(--ink)}.journal-entry img{width:78px;aspect-ratio:9/16;height:auto;object-fit:cover;border-radius:12px;background:#171717}.journal-date{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;font-weight:800}.journal-entry h3{margin:5px 0 6px;font:700 20px/1.1 Georgia,serif}.journal-birds{color:var(--muted);font-size:13px;line-height:1.45}.brief-block{margin:14px 0;padding:14px;background:var(--soft);border-radius:15px}.brief-block h4{margin:0 0 6px}.brief-block p{margin:0;color:var(--muted);line-height:1.5}.exhibition-panel{margin:18px 0;padding:18px;background:var(--card);border:1px solid var(--line);border-radius:20px}.exhibition-kicker{text-transform:uppercase;letter-spacing:.12em;font-size:11px;font-weight:800;color:var(--muted);margin:0 0 8px}.exhibition-panel h3{font:700 22px/1.15 Georgia,serif;margin:0 0 9px}.exhibition-panel p{margin:0;color:var(--muted);line-height:1.6}.exhibition-section{padding:16px 0;border-top:1px solid var(--line)}.exhibition-section:first-child{padding-top:0;border-top:0}.bird-groups{display:grid;gap:12px}.bird-group-label{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.09em;font-weight:800;color:var(--muted);margin-bottom:7px}.bird-role-list{display:flex;flex-wrap:wrap;gap:7px}.bird-role-list span{background:var(--soft);padding:7px 10px;border-radius:999px;font-size:13px}.bird-role-list.featured span{background:#e9dfc8}.exhibition-collection{font-weight:800;color:var(--ink)!important}.gallery-plaque{margin:14px 0 18px;padding:18px 18px 16px;background:#f1eee7;border-left:4px solid #9b8b70;border-radius:4px 16px 16px 4px}.gallery-plaque .detail-title{margin:0 0 7px}.gallery-plaque .detail-meta{margin:0 0 12px}.plaque-collection{font:italic 18px/1.3 Georgia,serif;color:var(--ink);margin:0 0 8px}.plaque-facts{display:flex;flex-wrap:wrap;gap:6px 10px;color:var(--muted);font-size:12px;line-height:1.45}.plaque-facts span+span:before{content:'·';margin-right:10px;color:#a49b8d}
.bird-activity{display:grid;gap:8px;margin-top:10px}.bird-activity-item{background:var(--soft);border-radius:12px;padding:10px 12px}.bird-activity-item span{display:block;font-size:11px;font-weight:750;color:var(--muted)}.bird-activity-item strong{display:block;font-size:14px;margin-top:3px;line-height:1.35}.bird-activity-note{font-size:11px;color:var(--muted);margin:8px 0 0}.bird-live-head{display:flex;justify-content:space-between;align-items:flex-start;gap:14px}.bird-live-head h3{font:700 25px/1.1 Georgia,serif;margin:4px 0 5px}.bird-live-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:#63806f;margin-right:7px;box-shadow:0 0 0 5px rgba(99,128,111,.12)}.bird-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin-top:15px}.bird-stat{background:var(--soft);border-radius:15px;padding:12px}.bird-stat strong{display:block;font-size:20px}.bird-stat span{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.07em}.bird-history-controls{display:grid;grid-template-columns:auto 1fr auto;gap:8px;align-items:center;margin-bottom:12px}.bird-history-controls input{min-width:0;padding:11px;border:1px solid var(--line);border-radius:13px;background:#fff;color:var(--ink)}.bird-grid{display:grid;gap:10px}.bird-card{display:grid;grid-template-columns:112px 1fr;min-height:112px;background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;box-shadow:0 6px 20px rgba(33,38,35,.05)}.bird-illustration{width:112px;height:112px;object-fit:contain;object-position:center;background:#e8e1d3;display:block}.bird-fallback{width:112px;height:112px;background:#e7e2d7;display:grid;place-items:center;font:700 34px Georgia,serif;color:#817869}.bird-copy{padding:12px 13px;min-width:0}.bird-copy h3{font:700 19px/1.1 Georgia,serif;margin:0 0 4px}.bird-scientific{font-size:11px;color:var(--muted);font-style:italic;margin-bottom:7px}.bird-meta{font-size:12px;color:var(--muted);line-height:1.5}.bird-excluded{display:inline-block;margin-top:7px;padding:4px 7px;border-radius:999px;background:#efe2dc;color:#794f42;font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.05em}.bird-credit{margin-top:5px;font-size:10px;color:#96918a}.bird-session-note{color:var(--muted);font-size:12px;margin:5px 0 0}.bird-entry{display:grid;gap:5px}.bird-entry .bird-card{width:100%}.bird-remove-sighting{justify-self:end;border:1px solid var(--line);border-radius:9px;background:var(--card);color:var(--danger);padding:7px 11px;font-size:12px;font-weight:700}.sighting-help{line-height:1.45}.bird-refresh{font-size:11px;color:var(--muted)}
.bird-name-line{display:flex;flex-wrap:wrap;align-items:center;gap:5px 8px;margin-bottom:4px}.bird-name-line h3{margin:0}.bird-rarity{display:inline-flex;align-items:center;font-size:10px;line-height:1.25;font-weight:750;padding:3px 6px;border-radius:7px;background:#edf0ec;color:#465b4d;white-space:nowrap}.bird-rarity.rarity-uncommon{background:#f0e9da;color:#78603b}.bird-rarity.rarity-scarce,.bird-rarity.rarity-rare{background:#f3e0d7;color:#854933}.bird-rarity.rarity-unrated{background:#eeeae4;color:#74716c}.field-guide-rarity{margin:5px 0 2px}.field-guide-rarity .bird-rarity{font-size:9px}
.field-guide-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin-bottom:10px}.field-guide-head h2{margin:0}.field-guide-summary{font-size:12px;color:var(--muted);text-align:right}.field-guide-filters{display:flex;gap:7px;margin-bottom:11px}.field-guide-filter{border:1px solid var(--line);background:var(--card);color:var(--ink);padding:8px 11px;border-radius:999px;font-size:12px;font-weight:750}.field-guide-filter.active{background:var(--accent);border-color:var(--accent);color:#fff}.field-guide-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px}.field-guide-tile{background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden;min-width:0;box-shadow:0 5px 16px rgba(33,38,35,.04)}.field-guide-tile img{width:100%;aspect-ratio:1;object-fit:cover;background:#e8e1d3;display:block}.field-guide-copy{padding:9px}.field-guide-name{font-weight:800;font-size:13px;line-height:1.15;min-height:30px}.field-guide-state{display:inline-block;margin-top:6px;padding:4px 6px;border-radius:999px;background:#e4ece6;color:#466252;font-size:9px;font-weight:850;text-transform:uppercase;letter-spacing:.05em}.field-guide-state.missing{background:#efe2dc;color:#794f42}.field-guide-credit{margin-top:5px;font-size:9px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.field-guide-problem{margin-top:4px;font-size:9px;color:#794f42;line-height:1.3}.field-guide-state.custom{background:#e6e4f1;color:#58506f}.field-guide-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;margin-top:8px}.field-guide-action{border:1px solid var(--line);background:#f7f5ef;color:var(--ink);padding:6px 5px;border-radius:9px;font-size:9px;font-weight:800}.field-guide-action.restore{background:#fff}.field-guide-action:disabled{opacity:.55}.field-guide-override-status{margin:0 0 10px;font-size:11px;color:var(--muted)}
.bird-card-link{color:inherit;text-decoration:none;cursor:pointer}.bird-card-link:hover,.bird-card-link:focus-visible{border-color:var(--accent)}.bird-card-link:focus-visible,.field-guide-species-link:focus-visible,.field-guide-rspb:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.rspb-hint{display:block;margin-top:6px;font-size:11px;font-weight:800;color:var(--accent)}.field-guide-species-link{display:block;color:inherit;text-decoration:none}.field-guide-species-link:hover .field-guide-name{text-decoration:underline}.field-guide-rspb{display:inline-block;margin-top:8px;font-size:11px;font-weight:800;color:var(--accent);text-decoration:underline;text-underline-offset:2px}

.field-guide-controls{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0 0 12px}.field-guide-controls input{grid-column:1/-1}.field-guide-controls input,.field-guide-controls select{width:100%;min-width:0;padding:10px 11px;border:1px solid var(--line);border-radius:12px;background:#fff;color:var(--ink)}.field-guide-open{display:block;width:100%;border:0;padding:0;background:transparent;text-align:left;color:inherit;cursor:pointer}.field-guide-open:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.field-guide-open .field-guide-name{margin:0}.field-guide-open:hover .field-guide-name{text-decoration:underline}.bird-profile-image{width:min(100%,260px);aspect-ratio:1;object-fit:contain;display:block;margin:auto;background:#eee9dd;border-radius:16px}.bird-profile-facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:14px 0}.bird-profile-fact{padding:12px;background:var(--soft);border-radius:12px;line-height:1.4}.bird-profile-fact span{display:block;font-size:11px;color:var(--muted);margin-bottom:5px}.bird-profile-fact strong{font-size:13px}.bird-profile-history{margin-top:18px;border-top:1px solid var(--line);padding-top:14px}.bird-profile-months{display:grid;gap:7px;margin:12px 0}.bird-profile-month{display:grid;grid-template-columns:57px 1fr 35px;align-items:center;gap:9px;font-size:12px;color:var(--muted)}.bird-profile-track{background:var(--soft);height:11px;border-radius:12px;overflow:hidden}.bird-profile-bar{height:100%;background:#658574;border-radius:12px}.bird-profile-link{display:inline-block;margin:12px 0;color:var(--accent);font-weight:750}.bird-profile-note{color:var(--muted);font-size:12px;line-height:1.5}
.health-overview{width:100%;display:flex;align-items:center;gap:11px;text-align:left;color:var(--ink);padding:14px 18px;cursor:pointer}.health-indicator{width:11px;height:11px;border-radius:50%;background:#a28c57;flex-shrink:0}.health-indicator.ok{background:#4b8263}.health-indicator.error{background:#bd5555}.health-indicator.warning{background:#bb9650}.health-overview .health-summary{flex:1;min-width:0}.health-overview .health-summary strong{display:block}.health-overview .health-summary small{display:block;color:var(--muted);margin-top:3px}.health-row{display:flex;gap:12px;justify-content:space-between;align-items:start;padding:12px 0;border-bottom:1px solid var(--line)}.health-row:last-child{border:0}.health-state{font-size:12px;font-weight:800;white-space:nowrap}.health-state.ok{color:#417556}.health-state.error{color:#ab3939}.health-state.warning,.health-state.unknown{color:#936d31}
#alm-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:4px;text-align:center}
#alm-grid button{padding:9px 0;border:1px solid transparent;border-radius:8px;background:var(--soft);color:var(--ink)}
#alm-grid .unknown{border:1px dashed #999;background:transparent}
#alm-grid .few{background:#d6e6d6;color:#182e25}
#alm-grid .some{background:#8ab49c;color:#12271e}
#alm-grid .many{background:#305444;color:white}
#almanac summary{cursor:pointer}
#alm-body select,#alm-body input{width:100%;min-width:0}
#alm-rows td{padding:6px 3px;border-top:1px solid var(--line);font-size:13px}
.visitor-leaderboard{margin-top:18px}.visitor-leaderboard .lb-title{font:700 22px/1.2 Georgia,serif;margin:0 0 7px}.lb-controls{display:flex;gap:6px;flex-wrap:wrap;margin:13px 0}.lb-period{flex:1;border:1px solid var(--line);background:var(--soft);color:var(--ink);border-radius:11px;padding:10px 7px;white-space:nowrap;font-size:12px;font-weight:750;min-width:60px}.lb-period.active{background:var(--accent);color:#fff;border-color:var(--accent)}.lb-progress{font-size:12px;color:var(--muted);line-height:1.45;padding:3px 0 11px}.lb-list{display:grid;gap:12px}.lb-entry{display:grid;gap:6px}.lb-line{display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:13px}.lb-name{font-weight:750;min-width:0}.lb-numbers{color:var(--muted);font-variant-numeric:tabular-nums;flex-shrink:0}.lb-score{font-weight:850;color:var(--accent)}.lb-track{height:10px;background:var(--soft);border-radius:999px;overflow:hidden}.lb-fill{background:#668878;height:100%;border-radius:999px;min-width:0;transition:width .3s ease}.lb-entry:first-child .lb-fill{background:#345b48}.lb-note{font-size:11px;line-height:1.5;color:var(--muted);margin:12px 0 0}
@media(min-width:700px){.home-overview{grid-template-columns:340px minmax(0,1fr)}.hero{width:100%;margin:0}.art-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.quick-grid{grid-template-columns:repeat(3,1fr)}.field-guide-grid{grid-template-columns:repeat(5,minmax(0,1fr))}.sheet{width:min(760px,100%);margin:0 auto;border-radius:28px 28px 0 0}}
</style>
</head>
<body>
<main class="app">
<header class="topbar"><div class="brand">BirdCanvas</div><div class="version">v__BIRDCANVAS_VERSION__</div></header>
<section id="home" class="panel active">
  <div class="home-overview">
    <div class="card hero" id="hero"><div class="hero-empty">Loading portrait artwork…</div></div>
    <div class="home-status">
      <div class="card mode-row"><div><div class="pill" id="mode-pill"><span class="dot"></span>Automatic</div><div class="subtle" id="hero-subtle">Loading…</div></div><button id="end-override" class="btn secondary hidden">End now</button></div>
      <div id="assurance-card" class="card form-card">
        <strong id="assurance-title">Checking BirdCanvas artwork…</strong>
        <p id="assurance-message" class="subtle">GalleryOS is checking the current BirdCanvas artwork.</p>
      </div>
      <button id="health-overview" class="card section health-overview" data-go="system" type="button"><span id="health-dot" class="health-indicator warning"></span><span class="health-summary"><strong id="health-headline">Checking BirdCanvas systems…</strong><small id="health-subtitle">Generation, displays and backups</small></span><span aria-hidden="true">›</span></button>
      <div class="card form-card">
        <strong>BirdNET activity</strong>
        <div class="bird-activity">
          <div class="bird-activity-item"><span>Last accepted bird</span><strong class="activity-accepted">Checking…</strong></div>
          <div class="bird-activity-item"><span>Latest BirdNET detection</span><strong class="activity-latest">Checking…</strong></div>
        </div>
        <p class="bird-activity-note activity-note">Checking BirdNET-Go…</p>
    <a class="bird-profile-link" href="http://__BIRDNET_TAILSCALE_HOST__:8080/" target="_blank" rel="noopener noreferrer">Open BirdNET-Go via Tailscale ↗</a>
      </div>
      <div class="card form-card"><strong>Portrait display</strong><div class="subtle">Artwork is prepared for the Frame in 9:16 portrait format.</div></div>
      <div class="card form-card"><strong>Next change</strong><div class="subtle" id="next-change">Loading…</div></div>
    </div>
  </div>
  <div class="section"><h2>Quick actions</h2><div class="quick-grid"><button class="quick" data-go="add"><strong>＋ Add artwork</strong><span>Upload from your phone</span></button><button class="quick" data-go="schedule"><strong>Calendar</strong><span>Plan a temporary display</span></button><button class="quick" data-go="library"><strong>Library</strong><span id="library-count">Browse artwork</span></button><button class="quick" data-filter="favourites"><strong>★ Favourites</strong><span id="fav-count">Your saved pieces</span></button><button class="quick" data-go="birds"><strong>Garden visitors</strong><span>Live birds heard and daily history</span></button><button class="quick" data-go="journal"><strong>BirdCanvas journal</strong><span>Browse the garden through time</span></button><button class="quick" data-go="generation"><strong>BirdCanvas generation</strong><span>Frequency and excluded birds</span></button><button class="quick" data-go="settings"><strong>Display settings</strong><span>Hours, blackout and rotation</span></button><button class="quick" data-go="system"><strong>System status</strong><span>Health, backup and diagnostics</span></button></div></div>
</section>
<section id="add" class="panel"><h2>Add artwork</h2><form id="upload-form" class="card form-card"><div id="upload-preview" class="upload-preview"><div><strong>No image selected</strong><br><span>JPG, PNG or WebP · up to 20 MB</span></div></div><div class="field section"><label>Image</label><input id="upload-image" name="image" type="file" accept="image/jpeg,image/png,image/webp" required></div><div class="field"><label>Title</label><input id="upload-title" maxlength="120" placeholder="Custom artwork"></div><div class="field"><label>What should happen?</label><select id="upload-action"><option value="now">Display now</option><option value="schedule">Schedule it</option><option value="save">Save to library</option></select></div><div id="upload-now"><div class="field"><label>Display for</label><select id="upload-duration"><option value="30">30 minutes</option><option value="60" selected>1 hour</option><option value="180">3 hours</option><option value="360">6 hours</option><option value="720">12 hours</option><option value="1440">24 hours</option></select></div></div><div id="upload-schedule" class="hidden"><div class="field"><label>Starts</label><input id="upload-start" type="datetime-local"></div><div class="field"><label>Ends</label><input id="upload-end" type="datetime-local"></div></div><button id="upload-button" class="btn" type="submit">Upload and display</button><div id="upload-status" class="status"></div></form></section>
<section id="schedule" class="panel"><h2>Schedule</h2><div class="card form-card"><div class="field"><label>Artwork</label><select id="schedule-artwork"></select></div><div class="field"><label>Starts</label><input id="schedule-start" type="datetime-local"></div><div class="field"><label>Ends</label><input id="schedule-end" type="datetime-local"></div><button id="schedule-button" class="btn">Add schedule</button><div id="schedule-status" class="status"></div></div><div class="section"><h2>Upcoming and active</h2><div id="schedules" class="card form-card"></div></div></section>
<section id="journal" class="panel"><div class="journal-head"><div><h2>BirdCanvas journal</h2><p>A dated record of the artwork and birds from your garden.</p></div></div><div id="journal-content"></div></section>
<section id="birds" class="panel">
  <div class="journal-head"><div><h2>Garden visitors</h2><p>BirdNET-Go recordings and birds you have spotted yourself, independent of the artwork.</p></div><div id="bird-refresh" class="bird-refresh"></div></div>
  <div class="card form-card">
    <div class="bird-live-head"><div><div class="eyebrow"><span class="bird-live-dot"></span>Current collection</div><h3 id="bird-session-title">Listening…</h3><p id="bird-session-note" class="bird-session-note">Loading BirdNET-Go observations.</p></div><button id="bird-live-button" class="btn secondary" type="button">Current collection</button></div>
    <div class="bird-stats"><div class="bird-stat"><strong id="bird-species-count">—</strong><span>Species</span></div><div class="bird-stat"><strong id="bird-detection-count">—</strong><span>Detections</span></div><div class="bird-stat"><strong id="bird-sighting-count">—</strong><span>Seen</span></div><div class="bird-stat"><strong id="bird-last-heard">—</strong><span>Last heard</span></div></div>
    <div class="bird-activity">
      <div class="bird-activity-item"><span>Last accepted bird · current collection</span><strong class="activity-accepted">Checking…</strong></div>
      <div class="bird-activity-item"><span>Latest BirdNET detection · current collection</span><strong class="activity-latest">Checking…</strong></div>
    </div>
    <p class="bird-activity-note activity-note">Checking BirdNET-Go…</p>
    <a class="bird-profile-link" href="http://__BIRDNET_TAILSCALE_HOST__:8080/" target="_blank" rel="noopener noreferrer">Open BirdNET-Go via Tailscale ↗</a>
  </div>
  <form id="bird-sighting-form" class="card form-card section">
    <h2>Seen a bird BirdNET missed?</h2>
    <p class="subtle sighting-help">Record a bird you saw today. It is saved separately from BirdNET detections, appears on the Magic Mirror, and is considered for your next AI artwork (unless excluded).</p>
    <div class="field"><label for="bird-sighting-name">Bird species</label><input id="bird-sighting-name" list="bird-sighting-options" placeholder="e.g. Kingfisher" autocomplete="off" maxlength="90" required><datalist id="bird-sighting-options"></datalist></div>
    <button id="bird-sighting-save" class="btn" type="submit">+ Add sighting</button>
    <div id="bird-sighting-status" class="status" role="status"></div>
  </form>
  <div class="section"><h2>Daily birds</h2><p class="subtle">Calendar-day list used on the Magic Mirror · midnight to midnight.</p><div class="bird-history-controls"><button id="bird-prev-day" class="btn secondary" type="button">‹</button><input id="bird-date" type="date"><button id="bird-next-day" class="btn secondary" type="button">›</button></div></div>
  <div id="bird-grid" class="bird-grid"><div class="empty">Listening for birds…</div></div>
  <details class="card form-card visitor-leaderboard" id="almanac">
    <summary class="lb-title" style="cursor:pointer">Garden almanac</summary>
    <p class="subtle">BirdNET identifications are provisional. Manual sightings are marked separately. Gaps can affect comparisons.</p>
    <p id="alm-status" role="status"></p>
    <button type="button" class="btn secondary" id="alm-refresh">Refresh records</button>
    <div id="alm-body" hidden>
      <div class="field"><label for="alm-month">Month</label><input type="month" id="alm-month"></div>
      <div class="field"><label for="alm-species">Visitor</label><select id="alm-species"></select></div>
      <p id="alm-stats"></p><div id="alm-grid"></div><p class="subtle" id="alm-day" aria-live="polite"></p>
      <p id="alm-dawn"></p><p id="alm-away"></p><p id="alm-watch"></p>
      <details><summary id="alm-year"></summary><div style="overflow:auto;max-height:340px">
      <table style="width:100%;text-align:left"><thead><tr><th>Species</th><th>First</th><th>Last</th><th>Days</th></tr></thead><tbody id="alm-rows"></tbody></table></div></details>
    </div>
  </details>
  <div class="card form-card visitor-leaderboard" id="visitor-leaderboard">
    <h2 class="lb-title">Our most frequent visitors</h2>
    <p class="subtle">Top 10 species ranked by how many different days we heard them.</p>
    <div class="lb-controls" aria-label="Visitor ranking period">
      <button class="lb-period" type="button" data-leaderboard-period="7">7 days</button>
      <button class="lb-period active" type="button" data-leaderboard-period="30">30 days</button>
      <button class="lb-period" type="button" data-leaderboard-period="90">90 days</button>
      <button class="lb-period" type="button" data-leaderboard-period="all">All time</button>
    </div>
    <div id="lb-progress" class="lb-progress" role="status">Loading visitor history…</div>
    <div id="lb-list" class="lb-list"></div>
    <p class="lb-note">Visitor score is the percentage of days analysed when a species was heard, not the number of individual birds. Uses accepted detections at your current confidence threshold. Partial history is labelled while loading.</p>
  </div>
  <p class="subtle">Local frequency labels are indicative for North Tyneside and the nearby North East coast, not UK conservation status. Unexpected BirdNET identifications need checking.</p><p class="subtle">Field-guide illustrations are curated public-domain plates. Birds without a plate yet remain in the written list and get a simple fallback tile.</p>
  <div class="section">
    <div class="field-guide-head"><div><h2>Field-guide library</h2><p class="subtle">A starter set of common birds, plus every new species BirdCanvas records.</p></div><div id="bird-catalog-summary" class="field-guide-summary">Loading…</div></div>
    <div class="field-guide-filters"><button class="field-guide-filter active" type="button" data-bird-catalog-filter="all">All</button><button class="field-guide-filter" type="button" data-bird-catalog-filter="notable">Uncommon +</button><button class="field-guide-filter" type="button" data-bird-catalog-filter="missing">Missing images</button></div>
    <div class="field-guide-controls"><input id="bird-catalog-search" type="search" placeholder="Search birds or scientific names" aria-label="Search field guide"><select id="bird-catalog-group" aria-label="Bird family"><option value="all">All bird families</option></select><select id="bird-catalog-sort" aria-label="Sort field guide"><option value="az">Name A–Z</option><option value="recent">Most recently heard</option><option value="observed">Observed first</option></select></div>
    <input id="bird-override-file" type="file" accept="image/jpeg,image/png,image/webp" hidden>
    <div id="bird-override-status" class="field-guide-override-status">Replace any illustration from your phone; custom choices are kept across updates and used on the Magic Mirror too.</div>
    <div id="bird-catalog-grid" class="field-guide-grid"><div class="empty" style="grid-column:1/-1">Building field-guide library…</div></div>
  </div>
</section>
<section id="library" class="panel"><h2>Library</h2><div class="toolbar"><div class="search"><input id="search" type="search" placeholder="Search title or bird species"></div><div class="chips" id="chips"><button class="chip active" data-filter="all">All</button><button class="chip" data-filter="birdcanvas">BirdCanvas</button><button class="chip" data-filter="special">Special editions</button><button class="chip" data-filter="coast">North East</button><button class="chip" data-filter="custom">Custom</button><button class="chip" data-filter="favourites">Favourites</button><button class="chip" data-filter="hidden">Hidden</button></div></div><div class="library-summary"><span id="result-count">0 artworks</span><span id="collection-summary"></span></div><div id="art-grid" class="art-grid"></div></section>


<section id="generation" class="panel">
  <h2>BirdCanvas generation</h2>
  <div class="card form-card">
    <div class="field"><label for="generation-frequency">Artwork frequency</label>
      <select id="generation-frequency"><option value="daily">Daily · 04:00</option><option value="twice_weekly">Twice weekly · Monday and Thursday, 04:00</option><option value="weekly">Weekly · Monday, 04:00</option></select></div>
    <div class="field"><label for="excluded-birds">Excluded birds</label>
      <textarea id="excluded-birds" rows="5" placeholder="One name per line, e.g. gull" style="width:100%;padding:13px;border:1px solid var(--line);border-radius:13px;font:inherit"></textarea>
      <p class="subtle">A name matches any species containing that text. BirdNET keeps recording them; only artwork omits them.</p></div>
    <button id="save-generation" class="btn">Save generation settings</button>
    <button id="generation-now" class="btn secondary" type="button">Generate now</button>
    <div class="field section">
      <label for="generation-test-style">Creative style test</label>
      <select id="generation-test-style">
        __FEATURE_OPTIONS__
        <optgroup label="Animation">
          <option value="Playful cartoon">Playful cartoon</option>
          <option value="Cel-shaded anime">Cel-shaded anime</option>
        </optgroup>
        <optgroup label="Monochrome">
          <option value="Black-and-white ink">Black-and-white ink</option>
          <option value="Charcoal drawing">Charcoal drawing</option>
        </optgroup>
        <optgroup label="Modern / graphic">
          <option value="Pop art">Pop art</option>
          <option value="Constructivist modernism">Constructivist modernism</option>
          <option value="Mid-century modern">Mid-century modern</option>
          <option value="Bauhaus geometric design">Bauhaus geometric design</option>
          <option value="Swiss graphic modernism">Swiss graphic modernism</option>
        </optgroup>
        <optgroup label="Abstract / experimental">
          <option value="Abstract expressionism">Abstract expressionism</option>
          <option value="Geometric abstraction" selected>Geometric abstraction</option>
          <option value="Cubism">Cubism</option>
          <option value="Minimalism">Minimalism</option>
          <option value="Surrealism">Surrealism</option>
          <option value="Colour-field abstraction">Colour-field abstraction</option>
        </optgroup>
        <optgroup label="Illustration / print">
          <option value="Japanese woodblock">Japanese woodblock</option>
          <option value="Folk art">Folk art</option>
          <option value="Graphic novel">Graphic novel</option>
          <option value="Editorial illustration">Editorial illustration</option>
          <option value="Screenprint">Screenprint</option>
          <option value="Risograph">Risograph</option>
          <option value="Linocut">Linocut</option>
        </optgroup>
        <optgroup label="Material / sculptural">
          <option value="Stained glass">Stained glass</option>
          <option value="Paper collage">Paper collage</option>
          <option value="Cut-paper relief">Cut-paper relief</option>
          <option value="Ceramic mural">Ceramic mural</option>
          <option value="Mosaic mural">Mosaic mural</option>
        </optgroup>
        <optgroup label="Textile / fibre">
          <option value="Textile tapestry">Textile tapestry</option>
          <option value="Contemporary embroidery">Contemporary embroidery</option>
          <option value="Modern art quilt">Modern art quilt</option>
          <option value="Batik fabric artwork">Batik fabric artwork</option>
          <option value="Woven fibre abstraction">Woven fibre abstraction</option>
        </optgroup>
        <optgroup label="Photographic process">
          <option value="Cyanotype">Cyanotype</option>
          <option value="Photogram">Photogram</option>
          <option value="Solarised darkroom print">Solarised darkroom print</option>
          <option value="Lumen print">Lumen print</option>
          <option value="Gum bichromate print">Gum bichromate print</option>
        </optgroup>
        <optgroup label="Kinetic / optical">
          <option value="Op art">Op art</option>
          <option value="Moiré optical print">Moiré optical print</option>
          <option value="Kinetic sculpture study">Kinetic sculpture study</option>
          <option value="Optical stripe abstraction">Optical stripe abstraction</option>
        </optgroup>
        <optgroup label="Digital / new media">
          <option value="Generative algorithmic art">Generative algorithmic art</option>
          <option value="Pixel mosaic art">Pixel mosaic art</option>
          <option value="Glitch collage">Glitch collage</option>
          <option value="Low-poly digital sculpture">Low-poly digital sculpture</option>
          <option value="Vector isometric design">Vector isometric design</option>
        </optgroup>
        <optgroup label="Decorative / heritage">
          <option value="Art Deco">Art Deco</option>
          <option value="Art Nouveau">Art Nouveau</option>
          <option value="Arts and Crafts print">Arts and Crafts print</option>
          <option value="Cloisonné enamel">Cloisonné enamel</option>
        </optgroup>
        <optgroup label="Painterly / atmospheric">
          <option value="Oil painting">Oil painting</option>
          <option value="Impressionism">Impressionism</option>
          <option value="Watercolour">Watercolour</option>
          <option value="Pastel">Pastel</option>
          <option value="Atmospheric mixed media">Atmospheric mixed media</option>
        </optgroup>
      </select>
      <p class="subtle">Make another artwork using birds heard for the current image, even when none have been heard since. This does not reset the daily collection. The result is saved in Library and sent to the Frame.</p>
      <button id="generation-style-test" class="btn secondary" type="button">Generate style test</button>
    </div>
    <div id="generation-message" class="status"></div>
  </div>
  <div class="card form-card section"><strong>Current collection</strong><p id="generation-status" class="subtle">Checking BirdNET…</p></div>
</section>
<section id="system" class="panel">
  <h2>System status</h2>
  <div id="health-card" class="card form-card"><p>Checking GalleryOS…</p></div>
  <div class="card form-card section">
    <button id="create-backup" class="btn" type="button">Create backup</button>
    <button id="download-diagnostics" class="btn secondary" type="button">Download diagnostics</button>
    <div id="system-action-status" class="status"></div>
  </div>
</section>
<section id="settings" class="panel">
  <h2>Display settings</h2>
  <form id="display-settings-form" class="card form-card">
    <div class="field">
      <label><input id="display-enabled" type="checkbox"> Display enabled</label>
    </div>
    <div class="field">
      <label><input id="use-display-hours" type="checkbox"> Use overnight display hours</label>
    </div>
    <div id="display-hours-fields">
      <div class="field"><label>Black screen from</label><input id="sleep-start" type="time"></div>
      <div class="field"><label>Wake display at</label><input id="wake-time" type="time"></div>
    </div>
    <div class="field">
      <label><input id="wake-for-overrides" type="checkbox"> Wake for scheduled and temporary artwork</label>
    </div>
    <div class="field">
      <label>Screen rotation</label>
      <select id="display-rotation">
        <option value="0">Standard</option>
        <option value="90">90° clockwise</option>
        <option value="270">90° anticlockwise</option>
      </select>
    </div>
    <div class="field">
      <label>Artwork fit</label>
      <select id="display-fit-mode">
        <option value="contain">Show the whole artwork</option>
        <option value="cover">Fill the screen and crop edges</option>
      </select>
    </div>
    <div class="field">
      <label>Background behind artwork</label>
      <select id="display-background">
        <option value="black">Black</option>
        <option value="soft_black">Soft black</option>
        <option value="white">White</option>
      </select>
    </div>
    <div class="field">
      <label>Artwork transition</label>
      <select id="display-transition">
        <option value="fade">Gentle fade</option>
        <option value="slow_fade">Slow gallery fade</option>
        <option value="cut">Instant change</option>
      </select>
    </div>
    <div class="field">
      <label>Check for changes</label>
      <select id="display-poll-seconds">
        <option value="2">Every 2 seconds</option>
        <option value="5">Every 5 seconds</option>
        <option value="10">Every 10 seconds</option>
        <option value="30">Every 30 seconds</option>
      </select>
    </div>
    <button class="btn" type="submit">Save display settings</button>
    <div id="display-settings-status" class="status"></div>
  </form>
  <div class="card form-card section">
    <strong>How overnight mode works</strong>
    <p class="subtle">GalleryOS shows a pure black screen during sleeping hours. An active scheduled or temporary artwork can wake it automatically when that option is enabled.</p>
  </div>
</section>

</main>
<nav class="bottom-nav"><button class="nav active" data-go="home"><strong>⌂</strong>Home</button><button class="nav" data-go="birds"><strong>♩</strong>Birds</button><button class="nav" data-go="add"><strong>＋</strong>Add</button><button class="nav" data-go="schedule"><strong>◷</strong>Schedule</button><button class="nav" data-go="library"><strong>▦</strong>Library</button></nav>
<div id="bird-profile-modal" class="modal hidden" role="dialog" aria-modal="true" aria-label="Bird field guide profile"><div class="sheet"><div class="sheet-head"><strong>Bird field guide</strong><button id="bird-profile-close" class="close" type="button" aria-label="Close profile">×</button></div><div id="bird-profile-content" aria-live="polite">Loading profile…</div></div></div>
<div id="detail-modal" class="modal hidden"><div class="sheet"><div class="sheet-head"><strong>Exhibition</strong><button id="detail-close" class="close">×</button></div><img id="detail-img" class="detail-img" alt=""><div id="detail-plaque" class="gallery-plaque"><h2 id="detail-title" class="detail-title"></h2><p id="detail-meta" class="detail-meta"></p><p id="detail-plaque-collection" class="plaque-collection"></p><div class="plaque-facts"><span id="detail-plaque-medium"></span><span id="detail-plaque-origin"></span></div></div><div id="detail-species" class="species"></div><div id="detail-exhibition" class="exhibition-panel hidden"><div class="exhibition-section"><p class="exhibition-kicker">Curator's Notes</p><p id="detail-narrative"></p></div><div id="detail-bird-groups" class="exhibition-section bird-groups"></div><div class="exhibition-section"><p class="exhibition-kicker">Collection</p><h3 id="detail-collection"></h3><p id="detail-mood"></p></div><div class="exhibition-section"><p class="exhibition-kicker">Composition</p><p id="detail-composition"></p></div></div><details id="card-tools" class="exhibition-panel"><summary><strong>Make a greeting card</strong></summary>
<p>10 × 14 cm portrait front with a warm-white border. Upload the JPEG to your card printer, then paste the note on the back.</p>
<p><a id="card-download" download>Download card front</a></p>
<div class="field"><label for="card-note">Back-of-card note</label><textarea id="card-note" rows="4"></textarea></div>
<button id="card-copy" type="button" class="btn secondary">Copy note</button> <span id="card-status" role="status"></span>
</details><div class="rename-row"><input id="detail-rename" maxlength="120"><button id="rename-button" class="btn secondary">Rename</button></div><div class="field"><label for="detail-mount">Mount presentation</label><select id="detail-mount"><option value="auto">Automatic</option><option value="white_mount">White mount</option><option value="black_mount">Black mount</option><option value="no_mount">No mount</option></select><div id="mount-reason" class="subtle"></div></div><div class="action-grid"><button id="send-tv-button" class="btn">Send to TV</button><button id="apply-mount-button" class="btn secondary">Apply mount</button><button id="display-button" class="btn secondary">Display in GalleryOS</button><button id="schedule-detail-button" class="btn secondary">Schedule</button><button id="favourite-button" class="btn secondary">Favourite</button><button id="hide-button" class="btn secondary">Hide</button><button id="delete-button" class="btn danger hidden">Delete upload</button></div><div id="send-tv-status" class="status"></div></div></div>
<script>
const $=s=>document.querySelector(s),qa=s=>[...document.querySelectorAll(s)];let libraryData={artworks:[]},displayData=null,currentFilter='all',selectedArtwork=null,birdView='current',birdDate=null,birdLoading=false,birdCatalogData={birds:[]},birdCatalogFilter='all',birdCatalogQuery='',birdCatalogGroup='all',birdCatalogSort='az',birdProfileRequest=0,birdOverrideTarget=null;
async function api(url){const r=await fetch(url,{cache:'no-store'}),d=await r.json();if(!r.ok)throw new Error(d.error||'Request failed');return d}async function post(url,p={}){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)}),d=await r.json();if(!r.ok)throw new Error(d.error||'Request failed');return d}
function localIso(d){const p=n=>String(n).padStart(2,'0');return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`}
function fmt(v){if(!v)return '';const d=new Date(v);return Number.isNaN(d.getTime())?v:d.toLocaleString([], {dateStyle:'medium',timeStyle:'short'})}
function formatDate(v){if(!v)return '';const d=new Date(`${String(v).slice(0,10)}T12:00:00`);return Number.isNaN(d.getTime())?v:d.toLocaleDateString([], {day:'numeric',month:'long',year:'numeric'})}
function openPanel(id){qa('.panel').forEach(p=>p.classList.toggle('active',p.id===id));qa('.nav').forEach(n=>n.classList.toggle('active',n.dataset.go===id));window.scrollTo({top:0,behavior:'smooth'});if(id==='birds'){refreshBirds();refreshGeneration();refreshLeaderboard()}if(id==='system')refreshHealth();if(id==='library')renderLibrary();if(id==='journal')renderJournal()}
qa('[data-go]').forEach(b=>b.onclick=()=>openPanel(b.dataset.go));qa('[data-filter]').forEach(b=>b.onclick=()=>{currentFilter=b.dataset.filter;openPanel('library');setFilter(currentFilter)});
function controlImageUrl(artwork){
  if(!artwork||!artwork.image_url)return '';
  const revision=artwork.display_revision||artwork.revision||artwork.created_at||Date.now();
  const separator=artwork.image_url.includes('?')?'&':'?';
  return `${artwork.image_url}${separator}v=${encodeURIComponent(revision)}`;
}
function renderHero(s){
  displayData=s;
  const box=$('#hero'),a=s.artwork;
  if(!a){
    if(!box.querySelector('.hero-empty'))box.innerHTML='<div class="hero-empty">No valid BirdCanvas artwork is available.</div>';
  }else{
    const url=controlImageUrl(a);
    const existing=box.querySelector('img');
    if(!existing||existing.getAttribute('src')!==url){
      box.replaceChildren();
      const img=document.createElement('img');
      img.src=url;
      img.decoding='async';
      const grad=document.createElement('div');
      grad.className='hero-gradient';
      const label=document.createElement('div');
      label.className='hero-label';
      box.append(img,grad,label);
    }
    const label=box.querySelector('.hero-label');
    const modeLabel=
      s.mode==='automatic'?'Current BirdCanvas':
      s.mode==='fallback'?'BirdCanvas fallback':
      s.mode==='scheduled'?'Scheduled artwork':
      'Temporary artwork';

    label.innerHTML=`<div class="eyebrow">${modeLabel}</div><h1>${escapeHtml(a.title||a.id)}</h1><p>${a.collection==='birdcanvas'?(a.observation_date||'BirdCanvas'):'Custom collection'}</p>`;
  }

  const modeText=
    s.mode==='automatic'?'Current BirdCanvas':
    s.mode==='fallback'?'BirdCanvas fallback':
    s.mode==='scheduled'?'Scheduled':
    'Temporary override';

  $('#mode-pill').innerHTML=`<span class="dot"></span>${modeText}`;

  $('#hero-subtle').textContent=
    s.mode==='temporary_override'?`Ends ${fmt(s.override.ends_at)}`:
    s.mode==='scheduled'?`Returns to the current BirdCanvas artwork ${fmt(s.schedule.ends_at)}`:
    s.mode==='fallback'?'The most recent valid BirdCanvas artwork is being protected.':
    'The newest valid BirdCanvas artwork is controlling the display.';

  $('#end-override').classList.toggle('hidden',s.mode!=='temporary_override');

  const assurance=s.assurance||{};
  const assuranceTitle={
    current:'BirdCanvas artwork current',
    late:'BirdCanvas artwork delayed',
    fallback:'Using BirdCanvas fallback',
    missing:'BirdCanvas artwork unavailable'
  }[assurance.status]||'Current artwork assurance';

  $('#assurance-title').textContent=assuranceTitle;
  $('#assurance-message').textContent=assurance.message||(
    s.mode==='scheduled'||s.mode==='temporary_override'
      ?'The current BirdCanvas artwork will return automatically when this temporary artwork ends.'
      :'GalleryOS is protecting the current BirdCanvas artwork.'
  );
}
function renderNext(schedules){const future=schedules.filter(x=>new Date(x.starts_at)>new Date()).sort((a,b)=>new Date(a.starts_at)-new Date(b.starts_at));$('#next-change').textContent=displayData?.mode==='temporary_override'?`Return to automatic mode ${fmt(displayData.override.ends_at)}`:displayData?.mode==='scheduled'?`Current schedule ends ${fmt(displayData.schedule.ends_at)}`:future.length?`${future[0].artwork.title} · ${fmt(future[0].starts_at)}`:'When the next BirdCanvas artwork is published'}
function setFilter(filter){currentFilter=filter;qa('.chip').forEach(c=>c.classList.toggle('active',c.dataset.filter===filter));renderLibrary()}
function series(a){
  const c=a.creative_brief?.commission;
  return c?.place?'North East · '+c.place:c?.number?'№ '+String(c.number).padStart(3,'0')+' · '+c.event:'';
}
function filteredArtworks(){const q=$('#search').value.trim().toLowerCase();return libraryData.artworks.filter(a=>{const matchesFilter=currentFilter==='all'?!a.hidden:currentFilter==='favourites'?a.favourite&&!a.hidden:currentFilter==='special'?a.generation_frequency==='special'&&!a.hidden:currentFilter==='coast'?!!a.creative_brief?.commission?.place&&!a.hidden:currentFilter==='hidden'?a.hidden:a.collection===currentFilter&&!a.hidden;const hay=[a.title,series(a),a.observation_date,a.collection,...(a.species||[]),...(a.species_detected||[])].join(' ').toLowerCase();return matchesFilter&&(!q||hay.includes(q))})}
function monthLabel(value){const d=new Date(`${value||''}T12:00:00`);return Number.isNaN(d.getTime())?'Undated':d.toLocaleDateString(undefined,{month:'long',year:'numeric'})}
function renderJournal(){const box=$('#journal-content'),items=libraryData.artworks.filter(a=>a.collection==='birdcanvas'&&!a.hidden).sort((a,b)=>(b.observation_date||b.created_at).localeCompare(a.observation_date||a.created_at));box.replaceChildren();if(!items.length){box.innerHTML='<div class="empty">No BirdCanvas artwork has been archived yet.</div>';return}let activeMonth='';for(const a of items){const month=monthLabel(a.observation_date||a.created_at.slice(0,10));if(month!==activeMonth){activeMonth=month;const heading=document.createElement('h3');heading.className='journal-month';heading.textContent=month;box.append(heading)}const entry=document.createElement('button');entry.className='journal-entry';const featured=(a.species_used||a.species||[]),heard=(a.species_detected||featured);entry.innerHTML=`<img loading="lazy" decoding="async" src="${escapeHtml(a.thumbnail_url||a.image_url)}" alt=""><div><div class="journal-date">${escapeHtml(a.observation_date||a.created_at.slice(0,10))}</div><h3>${escapeHtml(a.title)}</h3><div class="journal-birds">${heard.length?`${heard.length} heard · ${featured.length} featured${a.observation_ended_at?` · ${a.detections_total} detections`:''}${featured.length?` · ${escapeHtml(featured.slice(0,4).join(', '))}${featured.length>4?'…':''}`:''}`:a.observation_fallback?`Previous observations · ${featured.length} featured`:'No species recorded'}</div></div>`;entry.onclick=()=>openDetail(a);box.append(entry)}}
function birdClock(value){if(!value)return '—';const d=new Date(value);return Number.isNaN(d.getTime())?'—':d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}
function rarityMarkup(bird){
  const info=bird&&bird.rarity||{};
  const level=['common','uncommon','scarce','rare','unrated'].includes(info.level)?info.level:'unrated';
  const label=typeof info.label==='string'&&info.label?info.label:'Unrated';
  const explanation=[info.region||'North Tyneside / North East coast',info.context||'Local status not assessed','Indicative frequency, not a verified detection'].join(' · ');
  return `<span class="bird-rarity rarity-${level}" title="${escapeHtml(explanation)}">Local: ${escapeHtml(label)}</span>`;
}
function localDateString(d=new Date()){const p=n=>String(n).padStart(2,'0');return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}`}
function moveBirdDate(offset){const base=birdDate?new Date(`${birdDate}T12:00:00`):new Date();base.setDate(base.getDate()+offset);const today=localDateString();const value=localDateString(base);birdDate=value>today?today:value;birdView='day';$('#bird-date').value=birdDate;refreshBirds()}
function renderBirdSession(session){
  $('#bird-session-title').textContent=session.kind==='current'?'Birds heard or seen in this collection':session.label;
  const start=fmt(session.start),end=session.kind==='current'?'now':fmt(session.end);
  $('#bird-session-note').textContent=session.kind==='current'?`Since the last BirdCanvas artwork generation (${start}) · updates while this page is open`:`Calendar day · ${start} to ${end}`;
  $('#bird-species-count').textContent=String(session.species_count??0);
  $('#bird-detection-count').textContent=String(session.detections_total??0);
  $('#bird-sighting-count').textContent=String(session.sightings_total??0);
  $('#bird-last-heard').textContent=birdClock(session.last_detection);
  $('#bird-refresh').textContent=`Updated ${new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}`;
  $('#bird-live-button').classList.toggle('secondary',session.kind!=='current');
  const grid=$('#bird-grid');grid.replaceChildren();
  const birds=Array.isArray(session.birds)?session.birds:[];
  if(!birds.length){grid.innerHTML='<div class="empty">No birds heard or seen in this period yet.</div>';return}
  for(const bird of birds){
    const rspb=typeof bird.rspb_url==='string'&&bird.rspb_url.startsWith('https://www.rspb.org.uk/birds-and-wildlife/')?bird.rspb_url:'';
    const card=document.createElement(rspb?'a':'article');card.className='bird-card'+(rspb?' bird-card-link':'');
    if(rspb){card.href=rspb;card.target='_blank';card.rel='noopener noreferrer';card.setAttribute('aria-label',`Open RSPB species guide for ${bird.name} (new tab)`)}
    const illustration=bird.illustration||null;
    const visual=illustration
      ?`<img class="bird-illustration" src="${escapeHtml(illustration.image_url)}" alt="${escapeHtml(bird.name)} illustration" loading="lazy">`
      :`<div class="bird-fallback" aria-hidden="true">${escapeHtml((bird.name||'?').slice(0,1))}</div>`;
    const excluded=bird.excluded_from_artwork?'<span class="bird-excluded">Excluded from artwork</span>':'';
    const credit=illustration?`<div class="bird-credit">${escapeHtml([illustration.artist,illustration.license].filter(Boolean).join(' · '))}</div>`:'';
    const heard=bird.detections?(`${bird.detections} detection${bird.detections===1?'':'s'} · last heard ${birdClock(bird.last_heard)} · best ${Math.round((bird.max_confidence||0)*100)}%`):'';
    const seen=bird.manually_seen?`Seen manually at ${birdClock(bird.last_seen_manually)}`:'';
    card.innerHTML=`${visual}<div class="bird-copy"><div class="bird-name-line"><h3>${escapeHtml(bird.name)}</h3>${rarityMarkup(bird)}</div><div class="bird-scientific">${escapeHtml(bird.scientific_name||'')}</div><div class="bird-meta">${escapeHtml([heard,seen].filter(Boolean).join(' · '))}</div>${excluded}${credit}${rspb?'<div class="rspb-hint">RSPB species guide ↗</div>':''}</div>`;
    const entry=document.createElement('div');entry.className='bird-entry';entry.append(card);
    if(bird.sighting_ids?.length){
      const remove=document.createElement('button');remove.type='button';remove.className='bird-remove-sighting';remove.textContent='Remove manual sighting';
      remove.onclick=async()=>{if(!confirm(`Remove your manual sighting of ${bird.name}?`))return;remove.disabled=true;try{await post('/api/birds/sightings/delete',{id:bird.sighting_ids.at(-1)});await refreshBirds();}catch(error){alert(error.message);remove.disabled=false}};
      entry.append(remove);
    }
    grid.append(entry);
  }
}
$('#bird-sighting-form').onsubmit=async event=>{
  event.preventDefault();
  const name=$('#bird-sighting-name').value.trim(),status=$('#bird-sighting-status'),button=$('#bird-sighting-save');
  if(!name)return;
  const matching=(birdCatalogData.birds||[]).find(b=>b.name.toLowerCase()===name.toLowerCase());
  button.disabled=true;status.textContent='Saving sighting…';
  try{
    const result=await post('/api/birds/sightings',{name:matching?.name||name,scientific_name:matching?.scientific_name||''});
    status.textContent=result.duplicate?'Already recorded today.':'Sighting saved. It will appear in Daily birds and on the Magic Mirror.';
    $('#bird-sighting-name').value='';birdDate=localDateString();birdView='day';$('#bird-date').value=birdDate;
    await refreshBirds();
  }catch(error){status.textContent=error.message}finally{button.disabled=false}
};
async function refreshBirds(){
  if(birdLoading)return;
  birdLoading=true;
  try{
    const url=birdView==='current'?'/api/birds/current':`/api/birds/day?date=${encodeURIComponent(birdDate||localDateString())}`;
    const data=await api(url);
    renderBirdSession(data);
    await refreshBirdCatalogue();
  }catch(error){
    $('#bird-grid').innerHTML=`<div class="empty">${escapeHtml(error.message)}</div>`;
    $('#bird-refresh').textContent='Unable to refresh';
  }finally{birdLoading=false}
}

function renderBirdCatalogue(){
  const grid=$('#bird-catalog-grid');
  const all=Array.isArray(birdCatalogData.birds)?birdCatalogData.birds:[];
  let birds=birdCatalogFilter==='missing'?all.filter(b=>!b.image_ready):birdCatalogFilter==='notable'?all.filter(b=>['uncommon','scarce','rare'].includes(b.rarity?.level)):all;
  if(birdCatalogQuery)birds=birds.filter(b=>(b.name+' '+(b.scientific_name||'')).toLowerCase().includes(birdCatalogQuery));
  if(birdCatalogGroup!=='all')birds=birds.filter(b=>(b.profile?.group||'Other / not yet profiled')===birdCatalogGroup);
  birds=[...birds].sort((a,b)=>birdCatalogSort==='recent'||birdCatalogSort==='observed'?
    (Number(!!(b.heard||b.sighted))-Number(!!(a.heard||a.sighted))) || (birdCatalogSort==='recent'?String(b.last_seen||'').localeCompare(String(a.last_seen||'')):String(a.first_seen||'').localeCompare(String(b.first_seen||''))) || a.name.localeCompare(b.name):
    a.name.localeCompare(b.name));
  const customCount=all.filter(b=>b.overridden).length;
  $('#bird-catalog-summary').textContent=`${birdCatalogData.species_count||0} species · ${birdCatalogData.heard_count||0} heard · ${birdCatalogData.sighted_count||0} seen · ${birdCatalogData.missing_count||0} missing${customCount?` · ${customCount} custom`:''}`;
  const workerStatus=birdCatalogData.field_guide_generation||{};
  if(workerStatus.last_check){
    $('#bird-catalog-summary').textContent+=' · AI '+(workerStatus.used||0)+'/'+workerStatus.daily_limit+' attempts today · checked '+new Date(workerStatus.last_check).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  }
  qa('[data-bird-catalog-filter]').forEach(button=>button.classList.toggle('active',button.dataset.birdCatalogFilter===birdCatalogFilter));
  grid.replaceChildren();
  if(!birds.length){
    grid.innerHTML=`<div class="empty" style="grid-column:1/-1">${birdCatalogFilter==='missing'?'No missing field-guide images.':birdCatalogFilter==='notable'?'No assessed uncommon, scarce or rare birds yet.':'No species recorded yet.'}</div>`;
    return;
  }
  for(const bird of birds){
    const tile=document.createElement('article');
    tile.className='field-guide-tile';
    const state=bird.overridden?'Custom':bird.image_ready?'Ready':'Missing image';
    const stateClass=bird.overridden?'custom':bird.image_ready?'':'missing';
    const generation=bird.generation||{}, attempt=generation.attempt||{}, worker=birdCatalogData.field_guide_generation||{};
    const failure=attempt.error_type==='VerificationFailed'?'Species review did not pass':attempt.error_type==='ValueError'?'Image or review could not be validated':attempt.http_status?'API error (HTTP '+attempt.http_status+')':attempt.error_type||'Generation failed';
    let generationText='';
    if(generation.queued){
      if(worker.last_result==='no_api_key')generationText='Queued · API key missing';
      else if(worker.used>=worker.daily_limit)generationText='Queued · daily limit reached';
      else if(attempt.status==='started'&&Date.now()-Date.parse(attempt.at)<20*60*1000)generationText='Generating image…';
      else if(attempt.status==='failed')generationText='Queued for retry · '+failure;
      else generationText='Queued · awaiting production check';
    }else if(attempt.status==='failed')generationText='Last attempt failed · '+failure;
    else if(attempt.status==='started')generationText='Last attempt did not report completion';
    else if(attempt.status==='published')generationText='AI image verified and published';
    const generationInfo=generationText?'<div class="field-guide-problem">'+escapeHtml(generationText)+'</div>':'';
    const problem=!bird.image_ready&&bird.problem?`<div class="field-guide-problem">${escapeHtml(bird.problem)}</div>`:'';
    const credit=bird.artist?`<div class="field-guide-credit">${escapeHtml(bird.artist)}</div>`:'';
    const heard=bird.heard&&bird.sighted?'Heard by BirdNET · seen manually':bird.heard?'Heard by BirdNET':bird.sighted?'Seen manually':'Not observed yet';
    const regenerate=!bird.overridden&&(!bird.image_ready||bird.artist==='BirdCanvas AI field guide')?'<button class="field-guide-action" type="button" data-bird-regenerate>Generate AI image</button>':'';
    const restore=bird.overridden?'<button class="field-guide-action restore" type="button" data-bird-restore>Restore default</button>':'';
    const rspb=typeof bird.rspb_url==='string'&&bird.rspb_url.startsWith('https://www.rspb.org.uk/birds-and-wildlife/')?bird.rspb_url:'';
    const rspbAttrs=rspb?`href="${escapeHtml(rspb)}" target="_blank" rel="noopener noreferrer"`:'';
    const photo=`<img src="${escapeHtml(bird.image_url)}" alt="${escapeHtml(bird.name)} field-guide tile" loading="lazy">`;
    const linkedPhoto='<button class="field-guide-open" type="button" data-bird-profile aria-label="Open profile for '+escapeHtml(bird.name)+'">'+photo+'</button>';
    const name=`<div class="field-guide-name">${escapeHtml(bird.name)}</div>`;
    const linkedName='<button class="field-guide-open" type="button" data-bird-profile>'+name+'</button>';
    const rspbHint=rspb?`<a class="field-guide-rspb" ${rspbAttrs}>RSPB species guide ↗</a>`:'';
    tile.innerHTML=`${linkedPhoto}<div class="field-guide-copy">${linkedName}<div class="field-guide-rarity">${rarityMarkup(bird)}</div><div class="field-guide-credit">${heard}</div><span class="field-guide-state ${stateClass}">${state}</span>${credit}${problem}${generationInfo}${rspbHint}<div class="field-guide-actions"><button class="field-guide-action" type="button" data-bird-replace>Replace</button>${restore}${regenerate}</div></div>`;

    tile.querySelectorAll('[data-bird-profile]').forEach(button=>button.onclick=()=>openBirdProfile(bird));
    tile.querySelector('[data-bird-replace]').onclick=()=>{
      birdOverrideTarget=bird;
      const input=$('#bird-override-file');
      input.value='';
      input.click();
    };

    const generateButton=tile.querySelector('[data-bird-regenerate]');
    if(generateButton){
      generateButton.disabled=!!generation.queued;
      if(generation.queued)generateButton.textContent='Queued';
      generateButton.onclick=async()=>{
        if(!confirm('Queue an AI field-guide image for '+bird.name+'? This uses BirdCanvas API credit.'))return;
        generateButton.disabled=true;
        try{
          const result=await post('/api/birds/illustration/regenerate',{name:bird.name,scientific:bird.scientific_name||''});
          $('#bird-override-status').textContent=(result&&result.message)||'Field-guide image queued; check back after the next scheduled run.';
          await refreshBirdCatalogue();
        }catch(error){
          $('#bird-override-status').textContent=error.message;
          generateButton.disabled=false;
        }
      };
    }
    const restoreButton=tile.querySelector('[data-bird-restore]');
    if(restoreButton){
      restoreButton.onclick=async()=>{
        if(!confirm(`Restore ${bird.name} to its default field-guide illustration?`))return;
        restoreButton.disabled=true;
        $('#bird-override-status').textContent=`Restoring ${bird.name}…`;
        try{
          await post('/api/birds/illustration/restore',{name:bird.name,scientific:bird.scientific_name||''});
          $('#bird-override-status').textContent=`${bird.name} restored to the default illustration.`;
          await refreshBirds();
        }catch(error){
          $('#bird-override-status').textContent=error.message;
          restoreButton.disabled=false;
        }
      };
    }
    grid.append(tile);
  }
}
async function refreshBirdCatalogue(){
  try{
    birdCatalogData=await api('/api/birds/catalog');
    const options=$('#bird-sighting-options');options.replaceChildren();
    (birdCatalogData.birds||[]).forEach(b=>{const opt=document.createElement('option');opt.value=b.name;options.append(opt)});
    const family=$('#bird-catalog-group'),groups=[...new Set((birdCatalogData.birds||[]).map(b=>b.profile?.group||'Other / not yet profiled'))].sort();
    family.replaceChildren(new Option('All bird families','all'),...groups.map(g=>new Option(g,g)));
    family.value=birdCatalogGroup;
    if(family.selectedIndex<0){birdCatalogGroup='all';family.value='all';}
    renderBirdCatalogue();
  }catch(error){
    $('#bird-catalog-summary').textContent='Unable to load';
    $('#bird-catalog-grid').innerHTML=`<div class="empty" style="grid-column:1/-1">${escapeHtml(error.message)}</div>`;
  }
}

function renderLibrary(){const items=filteredArtworks(),grid=$('#art-grid');grid.replaceChildren();$('#result-count').textContent=`${items.length} artwork${items.length===1?'':'s'}`;const bc=libraryData.artworks.filter(a=>a.collection==='birdcanvas').length,cu=libraryData.artworks.filter(a=>a.collection==='custom').length;$('#collection-summary').textContent=`${bc} BirdCanvas · ${cu} custom`;if(!items.length){grid.innerHTML='<div class="empty" style="grid-column:1/-1">No artwork matches this view.</div>';return}for(const a of items){const tile=document.createElement('button');tile.className='art-tile';tile.innerHTML=`<img loading="lazy" decoding="async" src="${escapeHtml(a.thumbnail_url||a.image_url)}" alt=""><div class="tile-body"><div class="tile-title">${a.favourite?'<span class="fav">★</span> ':''}${escapeHtml(a.title)}</div><div class="tile-meta">${series(a)?escapeHtml(series(a))+'<br>':''}${a.collection==='birdcanvas'?(a.observation_date||'BirdCanvas'):'Custom'}</div></div>`;tile.onclick=()=>openDetail(a);grid.append(tile)}}
function cardNote(a){
  const lines=[a.title];
  if(a.collection==='birdcanvas'){
    const names=[...new Set(a.species_used||a.species||[])].slice(0,3);
    lines.push('Inspired by the birds of our North Shields garden.');
    if(names.length) lines.push('From this collection · '+names.join(' · '));
  }
  const date=new Date(a.created_at);
  const credit=a.collection==='birdcanvas'?'BirdCanvas':'GalleryOS';
  lines.push(a.created_at && Number.isFinite(date.getTime()) ? credit+' · '+date.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'Europe/London'}) : credit);
  return lines.filter(Boolean).join(String.fromCharCode(10));
}
$('#card-copy').onclick=async()=>{
  const field=$('#card-note');
  try{
    await navigator.clipboard.writeText(field.value);
    $('#card-status').textContent='Copied.';
  }catch{
    field.focus();
    field.select();
    $('#card-status').textContent=document.execCommand('copy')?'Copied.':'Text selected. Choose Copy on your device.';
  }
};
function openDetail(a){
  $('#card-tools').open=false;
  $('#card-download').href='/api/library/card-front.jpg?id='+encodeURIComponent(a.id);
  $('#card-note').value=cardNote(a);
  $('#card-status').textContent='';

  selectedArtwork=a;
  $('#detail-img').src=controlImageUrl(a);
  $('#detail-title').textContent=a.title;
  const detailDate=a.observation_started_at?`${formatDate(a.observation_started_at)}–${formatDate(a.observation_ended_at)} · ${a.detections_total} detections${a.sightings_total?` · ${a.sightings_total} manual sighting${a.sightings_total===1?'':'s'}`:''}`:a.observation_date?formatDate(a.observation_date):fmt(a.created_at);
   $('#detail-meta').textContent=[series(a),detailDate].filter(Boolean).join(' · ');
  const exhibition=a.exhibition||{};
  const brief=a.creative_brief||{};
  const plaqueCollection=exhibition.collection||a.creative_collection||brief.collection||'';
  $('#detail-plaque-collection').textContent=plaqueCollection;
  $('#detail-plaque-collection').classList.toggle('hidden',!plaqueCollection);
  $('#detail-plaque-medium').textContent=a.collection==='birdcanvas'?'BirdCanvas Collection · Digital artwork':'GalleryOS Custom Collection · Digital artwork';
  const visitorCount=Number(exhibition.visitor_count)||(a.species||[]).length;
  $('#detail-plaque-origin').textContent=a.collection==='birdcanvas'?(visitorCount?`Created from ${visitorCount} garden visitor${visitorCount===1?'':'s'}`:'Created from garden observations'):'Added to the GalleryOS library';
  $('#detail-rename').value=a.title;
  const sp=$('#detail-species');
  const showFlatSpecies=a.collection!=='birdcanvas'&&(a.species||[]).length;
  sp.replaceChildren(...(a.species||[]).map(x=>Object.assign(document.createElement('span'),{textContent:x})));
  sp.classList.toggle('hidden',!showFlatSpecies);

  const narrative=exhibition.narrative||'';
  const collection=exhibition.collection||a.creative_collection||brief.collection||'';
  const mood=a.mood||brief.mood||'';
  const composition=exhibition.composition||brief.composition||'';
  const exhibitionPanel=$('#detail-exhibition');
  const hasExhibition=a.collection==='birdcanvas'&&(narrative||collection||mood||composition);
  exhibitionPanel.classList.toggle('hidden',!hasExhibition);
  $('#detail-narrative').textContent=narrative;
  $('#detail-collection').textContent=collection;
  $('#detail-mood').textContent=mood;
  $('#detail-composition').textContent=composition;

  const groups=$('#detail-bird-groups');
  groups.replaceChildren();
  const featured=(a.species_used||a.species||[]).filter(Boolean);
  const heard=(a.species_detected||featured).filter(Boolean);
  const seen=(a.species_sighted||[]).filter(Boolean);
  const alsoHeard=heard.filter(name=>!featured.includes(name));
  const alsoSeen=seen.filter(name=>!featured.includes(name)&&!heard.includes(name));
  const birdGroups=[
    ['Featured in artwork',featured,'featured'],
    ['Also heard',alsoHeard,''],
    ['Also seen',alsoSeen,'']
  ];
  for(const [label,birds,kind] of birdGroups){
    if(!birds.length)continue;
    const group=document.createElement('div');
    const heading=document.createElement('span');
    heading.className='bird-group-label';
    heading.textContent=label;
    const list=document.createElement('div');
    list.className=`bird-role-list ${kind}`.trim();
    list.replaceChildren(...birds.map(name=>Object.assign(document.createElement('span'),{textContent:name})));
    group.append(heading,list);
    groups.append(group);
  }
  groups.classList.toggle('hidden',!groups.children.length);

  $('#favourite-button').textContent=a.favourite?'Remove favourite':'Favourite';
  $('#hide-button').textContent=a.hidden?'Unhide':'Hide';
  $('#delete-button').classList.toggle('hidden',a.collection!=='custom');
  const presentation=a.presentation||{};
  $('#detail-mount').value=presentation.mode||'auto';
  $('#mount-reason').textContent=presentation.decision_reason||'Automatic chooses the most suitable neutral mount from the artwork edges.';
  $('#send-tv-status').textContent='';
  $('#detail-modal').classList.remove('hidden');
}
function closeDetail(){$('#detail-modal').classList.add('hidden');selectedArtwork=null}$('#detail-close').onclick=closeDetail;$('#detail-modal').onclick=e=>{if(e.target.id==='detail-modal')closeDetail()};
$('#send-tv-button').onclick=async()=>{
  if(!selectedArtwork)return;
  const button=$('#send-tv-button'),status=$('#send-tv-status'),artworkId=selectedArtwork.id;
  button.disabled=true;
  button.textContent='Sending…';
  status.textContent='Preparing artwork for the Samsung Frame…';
  try{
    const result=await post('/api/artwork/send-to-frame',{artwork_id:artworkId});
    status.textContent=result.reused?'Displayed on TV using its existing Frame copy.':'Uploaded and displayed on TV.';
  }catch(error){
    status.textContent=error.message;
  }finally{
    button.disabled=false;
    button.textContent='Send to TV';
  }
};
$('#display-button').onclick=async()=>{await post('/api/override',{artwork_id:selectedArtwork.id,duration_minutes:60});closeDetail();openPanel('home');await refresh()};
$('#schedule-detail-button').onclick=()=>{$('#schedule-artwork').value=selectedArtwork.id;closeDetail();openPanel('schedule')};
$('#favourite-button').onclick=async()=>{await post('/api/artwork/update',{artwork_id:selectedArtwork.id,favourite:!selectedArtwork.favourite});await refresh();openDetail(libraryData.artworks.find(a=>a.id===selectedArtwork.id))};
$('#hide-button').onclick=async()=>{await post('/api/artwork/update',{artwork_id:selectedArtwork.id,hidden:!selectedArtwork.hidden});closeDetail();await refresh()};
$('#rename-button').onclick=async()=>{const title=$('#detail-rename').value.trim();if(!title)return;await post('/api/artwork/update',{artwork_id:selectedArtwork.id,title});await refresh();openDetail(libraryData.artworks.find(a=>a.id===selectedArtwork.id))};
$('#apply-mount-button').onclick=async()=>{const button=$('#apply-mount-button'),mode=$('#detail-mount').value;button.disabled=true;button.textContent='Applying…';try{await post('/api/artwork/presentation',{artwork_id:selectedArtwork.id,mode});await refresh();openDetail(libraryData.artworks.find(a=>a.id===selectedArtwork.id))}catch(e){alert(e.message)}finally{button.disabled=false;button.textContent='Apply mount'}};
$('#delete-button').onclick=async()=>{if(!confirm('Permanently delete this uploaded artwork?'))return;await post('/api/custom/delete',{artwork_id:selectedArtwork.id});closeDetail();await refresh()};
$('#search').addEventListener('input',renderLibrary);qa('.chip').forEach(c=>c.onclick=()=>setFilter(c.dataset.filter));
let leaderboardPeriod='30',leaderboardBusy=false,leaderboardPending=true,leaderboardRequest=0;
function renderLeaderboard(result){
  const analysed=result.analysed_days||0,total=result.total_days||0;
  const status=result.complete?'Ready':result.retrying_days?'Waiting to retry interrupted history':'Reading BirdNET history';
  $('#lb-progress').textContent=`${status} · ${analysed} of ${total} days analysed · ${result.from} to ${result.to}${result.complete?'':' · Scores provisional'}`;
  const box=$('#lb-list');
  box.replaceChildren();
  if(!result.birds?.length){
    const empty=document.createElement('p');empty.className='subtle';
    empty.textContent=result.complete?'No accepted bird detections for this period yet.':'Loading the first recorded days…';
    box.append(empty);
    return;
  }
  result.birds.forEach((bird,index)=>{
    const entry=document.createElement('div');entry.className='lb-entry';
    const line=document.createElement('div');line.className='lb-line';
    const name=document.createElement('span');name.className='lb-name';name.textContent=`${index+1}. ${bird.name}`;
    const numbers=document.createElement('span');numbers.className='lb-numbers';
    const score=document.createElement('strong');score.className='lb-score';score.textContent=`${bird.visitor_score}%`;
    numbers.textContent=`${bird.days_heard}/${analysed} days · `;numbers.append(score);
    const track=document.createElement('div');track.className='lb-track';track.setAttribute('role','progressbar');
    track.setAttribute('aria-label',`${bird.name}: ${bird.days_heard} of ${analysed} analysed days`);
    track.setAttribute('aria-valuemin','0');track.setAttribute('aria-valuemax','100');
    track.setAttribute('aria-valuenow',String(bird.visitor_score));
    const fill=document.createElement('div');fill.className='lb-fill';
    fill.style.width=`${Math.max(0,Math.min(100,Number(bird.visitor_score)||0))}%`;
    track.append(fill);line.append(name,numbers);entry.append(line,track);box.append(entry);
  });
}
async function refreshLeaderboard(){
  if(leaderboardBusy)return;
  leaderboardBusy=true;
  const requested=leaderboardPeriod;
  const request=++leaderboardRequest;
  try{
    const result=await api('/api/birds/leaderboard?period='+encodeURIComponent(requested));
    if(request===leaderboardRequest&&requested===leaderboardPeriod){
      leaderboardPending=!result.complete;
      renderLeaderboard(result);
    }
  }catch(error){
    leaderboardPending=true;
    $('#lb-progress').textContent='Visitor history unavailable: '+error.message;
  }finally{leaderboardBusy=false}
}
qa('[data-leaderboard-period]').forEach(button=>button.onclick=()=>{
  leaderboardPeriod=button.dataset.leaderboardPeriod;
  qa('[data-leaderboard-period]').forEach(item=>item.classList.toggle('active',item===button));
  // Allow an in-flight response to finish, but never render it for a different period.
  if(leaderboardBusy){
    leaderboardRequest++;
    const wait=setInterval(()=>{if(!leaderboardBusy){clearInterval(wait);refreshLeaderboard()}},250);
  }else refreshLeaderboard();
});

$('#bird-live-button').onclick=()=>{birdView='current';birdDate=null;$('#bird-date').value=localDateString();refreshBirds()};
$('#bird-date').onchange=()=>{if(!$('#bird-date').value)return;birdDate=$('#bird-date').value;birdView='day';refreshBirds()};
$('#bird-prev-day').onclick=()=>moveBirdDate(-1);
$('#bird-next-day').onclick=()=>moveBirdDate(1);
qa('[data-bird-catalog-filter]').forEach(button=>button.onclick=()=>{birdCatalogFilter=button.dataset.birdCatalogFilter;renderBirdCatalogue()});
$('#bird-catalog-search').oninput=e=>{birdCatalogQuery=e.target.value.trim().toLowerCase();renderBirdCatalogue()};
$('#bird-catalog-group').onchange=e=>{birdCatalogGroup=e.target.value;renderBirdCatalogue()};
$('#bird-catalog-sort').onchange=e=>{birdCatalogSort=e.target.value;renderBirdCatalogue()};

function closeBirdProfile(){birdProfileRequest++;$('#bird-profile-modal').classList.add('hidden')}
$('#bird-profile-close').onclick=closeBirdProfile;
$('#bird-profile-modal').onclick=e=>{if(e.target.id==='bird-profile-modal')closeBirdProfile()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#bird-profile-modal').classList.contains('hidden'))closeBirdProfile()});
function birdProfileFact(label,value){
  return value?'<div class="bird-profile-fact"><span>'+escapeHtml(label)+'</span><strong>'+escapeHtml(value)+'</strong></div>':'';
}
async function openBirdProfile(bird){
  const request=++birdProfileRequest;
  $('#bird-profile-modal').classList.remove('hidden');
  $('#bird-profile-content').innerHTML='<div class="empty">Loading bird profile and observation history…</div>';
  try{
    const data=await api('/api/birds/profile?name='+encodeURIComponent(bird.name)+'&scientific='+encodeURIComponent(bird.scientific_name||''));
    if(request!==birdProfileRequest)return;
    const b=data.bird,p=b.profile||{},h=data.history||{},months=(h.months||[]).slice(-12);
    const peak=Math.max(1,...months.map(m=>Number(m.days_heard)||0));
    const chart=months.map(m=>'<div class="bird-profile-month"><span>'+escapeHtml(m.month)+'</span><div class="bird-profile-track"><div class="bird-profile-bar" style="width:'+Math.max(0,Math.min(100,100*(Number(m.days_heard)||0)/peak))+'%"></div></div><strong>'+Number(m.days_heard||0)+'</strong></div>').join('');
    const pstats=birdProfileFact('First heard by BirdNET',b.heard?fmt(b.first_seen):'')
      +birdProfileFact('Last heard by BirdNET',b.heard?fmt(b.last_seen):'')
      +birdProfileFact('Days heard (analysed)',String(h.days_heard??0))
      +birdProfileFact('Accepted detections (analysed)',String(h.detections??0))
      +birdProfileFact('Manually logged sightings',String(h.manual_sightings??0))
      +birdProfileFact('Last seen manually',h.last_manually_seen?fmt(h.last_manually_seen):'');
    const facts=birdProfileFact('Family',p.group)
      +birdProfileFact('Typical length',p.length_cm?p.length_cm+' cm':'')
      +birdProfileFact('Habitat',p.habitat)+birdProfileFact('Diet',p.diet)
      +birdProfileFact('UK seasonality',p.season)
      +birdProfileFact('UK conservation (BoCC5)',p.conservation||'Not yet verified');
    const rspb=(b.rspb_url||'').startsWith('https://www.rspb.org.uk/birds-and-wildlife/')?b.rspb_url:'';
    $('#bird-profile-content').innerHTML=
      '<img class="bird-profile-image" alt="'+escapeHtml(b.name)+' field guide illustration" src="'+escapeHtml(b.image_url)+'">'
      +'<h2 class="detail-title">'+escapeHtml(b.name)+'</h2><p class="bird-scientific">'+escapeHtml(b.scientific_name||'')+'</p>'
      +'<div class="field-guide-rarity">'+rarityMarkup(b)+'</div>'
      +(p.identification?'<p>'+escapeHtml(p.identification)+'</p>':'<p class="bird-profile-note">Detailed identification notes for this species have not yet been reviewed.</p>')
      +'<div class="bird-profile-facts">'+facts+'</div>'
      +'<p class="bird-profile-note">Local rarity measures regional encounter frequency; UK conservation reflects national population concern. Neither confirms a BirdNET identification.</p>'
      +(rspb?'<a class="bird-profile-link" target="_blank" rel="noopener noreferrer" href="'+escapeHtml(rspb)+'">Read the RSPB bird guide ↗</a>':'')
      +'<div class="bird-profile-history"><h3>Our BirdCanvas history</h3><div class="bird-profile-facts">'+pstats+'</div><strong>Monthly days heard</strong>'
      +'<div class="bird-profile-months">'+(chart||'<p class="bird-profile-note">No history to show yet.</p>')+'</div>'
      +'<p class="bird-profile-note">'+Number(h.analysed_days||0)+' of '+Number(h.total_days||0)+' recording days analysed. '
      +(h.complete?'History complete for this window.':'History still backfilling; incomplete months cannot be treated as zero activity.')
      +' Only accepted BirdNET detections count towards the chart; manually seen birds are recorded separately.</p></div>';
  }catch(error){
    if(request===birdProfileRequest)$('#bird-profile-content').innerHTML='<div class="empty">'+escapeHtml(error.message)+'</div>';
  }
}

$('#bird-override-file').onchange=async event=>{
  const file=event.target.files&&event.target.files[0];
  const bird=birdOverrideTarget;
  if(!file||!bird)return;
  if(file.size>10*1024*1024){
    $('#bird-override-status').textContent='Replacement image must be 10 MB or smaller.';
    return;
  }

  const form=new FormData();
  form.append('image',file);
  form.append('name',bird.name);
  form.append('scientific',bird.scientific_name||'');
  $('#bird-override-status').textContent=`Replacing ${bird.name}…`;

  try{
    const response=await fetch('/api/birds/illustration',{method:'POST',body:form});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||'Replacement failed');
    $('#bird-override-status').textContent=`${bird.name} updated. The bird list and Magic Mirror will pick it up automatically.`;
    await refreshBirds();
  }catch(error){
    $('#bird-override-status').textContent=error.message;
  }finally{
    event.target.value='';
    birdOverrideTarget=null;
  }
};
function fillScheduleOptions(){const selected=$('#schedule-artwork').value;$('#schedule-artwork').replaceChildren();for(const a of libraryData.artworks.filter(a=>!a.hidden)){const o=document.createElement('option');o.value=a.id;o.textContent=`${a.title} · ${a.collection==='birdcanvas'?'BirdCanvas':'Custom'}`;$('#schedule-artwork').append(o)}if([...$('#schedule-artwork').options].some(o=>o.value===selected))$('#schedule-artwork').value=selected}
function renderSchedules(items){const box=$('#schedules');box.replaceChildren();if(!items.length){box.innerHTML='<p class="subtle">No upcoming schedules.</p>';return}for(const s of items){const row=document.createElement('div');row.className='schedule-row';row.innerHTML=`<strong>${escapeHtml(s.artwork.title)}</strong><p>${fmt(s.starts_at)} → ${fmt(s.ends_at)}</p>`;const del=document.createElement('button');del.className='btn ghost';del.textContent='Delete schedule';del.onclick=async()=>{if(confirm('Delete this schedule?')){await post('/api/schedules/delete',{schedule_id:s.id});await refresh()}};row.append(del);box.append(row)}}
function escapeHtml(v){return String(v??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]))}
function renderDisplaySettings(settings){
  $('#display-enabled').checked=settings.enabled!==false;
  $('#use-display-hours').checked=!!settings.use_display_hours;
  $('#sleep-start').value=settings.sleep_start||'23:00';
  $('#wake-time').value=settings.wake_time||'07:00';
  $('#wake-for-overrides').checked=settings.wake_for_overrides!==false;
  $('#display-rotation').value=String(settings.rotation||0);
  $('#display-fit-mode').value=settings.fit_mode||'contain';
  $('#display-background').value=settings.background||'black';
  $('#display-transition').value=settings.transition||'fade';
  $('#display-poll-seconds').value=String(settings.poll_seconds||5);
  $('#display-hours-fields').classList.toggle('hidden',!settings.use_display_hours);
}
let fullRefreshBusy=false;
async function refreshDisplayOnly(){
  try{renderHero(await api('/api/display'))}catch(e){console.error('Display refresh:',e)}
}
async function refresh(){
  if(fullRefreshBusy)return;
  fullRefreshBusy=true;
  try{
    // Show the current artwork without waiting for slower library queries.
    const displayTask=refreshDisplayOnly();
    const dataTask=Promise.all([api('/api/library'),api('/api/schedules'),api('/api/display/settings')]);
    const [library,schedules,settings]=await dataTask;
    libraryData=library;
    renderDisplaySettings(settings);
    fillScheduleOptions();
    if($('#library').classList.contains('active'))renderLibrary();
    if($('#journal').classList.contains('active'))renderJournal();
    renderSchedules(schedules.schedules);
    await displayTask;
    renderNext(schedules.schedules);
    $('#library-count').textContent=`${library.artworks.length} artworks`;
    $('#fav-count').textContent=`${library.artworks.filter(a=>a.favourite).length} favourites`;
  }catch(e){console.error('Gallery refresh:',e)}
  finally{fullRefreshBusy=false}
}
$('#end-override').onclick=async()=>{await post('/api/override/cancel');await refresh()};
$('#upload-action').onchange=()=>{const v=$('#upload-action').value;$('#upload-now').classList.toggle('hidden',v!=='now');$('#upload-schedule').classList.toggle('hidden',v!=='schedule');$('#upload-button').textContent=v==='now'?'Upload and display':v==='schedule'?'Upload and schedule':'Save to library'};
let previewUrl=null;$('#upload-image').onchange=e=>{const f=e.target.files[0];if(previewUrl)URL.revokeObjectURL(previewUrl);if(!f)return;previewUrl=URL.createObjectURL(f);$('#upload-preview').innerHTML=`<img src="${previewUrl}" alt="Preview">`;if(!$('#upload-title').value.trim())$('#upload-title').value=f.name.replace(/\.[^.]+$/,'').replace(/[-_]+/g,' ')};
$('#upload-form').onsubmit=async e=>{e.preventDefault();const file=$('#upload-image').files[0],action=$('#upload-action').value,status=$('#upload-status');if(!file){status.textContent='Choose an image first.';return}const form=new FormData();form.append('image',file);form.append('title',$('#upload-title').value);form.append('show_now',action==='now'?'true':'false');form.append('duration_minutes',$('#upload-duration').value);try{status.textContent='Uploading…';const r=await fetch('/api/upload',{method:'POST',body:form}),d=await r.json();if(!r.ok)throw new Error(d.error||'Upload failed');if(action==='schedule')await post('/api/schedules',{artwork_id:d.artwork.id,starts_at:$('#upload-start').value,ends_at:$('#upload-end').value});status.textContent=action==='now'?'Artwork is now displayed.':action==='schedule'?'Artwork uploaded and scheduled.':'Artwork saved to library.';await refresh();setTimeout(()=>openPanel(action==='now'?'home':action==='schedule'?'schedule':'library'),700)}catch(err){status.textContent=err.message}};$('#schedule-button').onclick=async()=>{try{await post('/api/schedules',{artwork_id:$('#schedule-artwork').value,starts_at:$('#schedule-start').value,ends_at:$('#schedule-end').value});$('#schedule-status').textContent='Schedule added.';await refresh()}catch(e){$('#schedule-status').textContent=e.message}};


function healthLabel(status){return {ok:'Healthy',warning:'Attention',error:'Problem',unknown:'Not verified'}[status]||'Unknown';}
const mainChecks=[['birdnet','BirdNET-Go'],['generation','Artwork generation'],['frame','Samsung Frame'],['mirror','Magic Mirror'],['backup','Nightly backup'],['cpu_temperature','Pi CPU temperature']];
function renderHealth(report){
  const checks=report.checks||{},overall=report.status||'unknown';
  $('#health-dot').className='health-indicator '+(overall==='ok'?'ok':overall==='error'?'error':'warning');
  $('#health-headline').textContent=overall==='ok'?'All BirdCanvas systems healthy':overall==='error'?'BirdCanvas needs attention':'Check BirdCanvas system status';
  const summary=mainChecks.filter(([key])=>checks[key]?.status!=='ok').map(([key,label])=>label);
  $('#health-subtitle').textContent=summary.length?summary.join(' · '):'Generation, displays and backups operational';
  const ordered=[...mainChecks,...Object.keys(checks).filter(key=>!mainChecks.some(([id])=>id===key)).map(key=>[key,key.replaceAll('_',' ')])];
  const rows=ordered.map(([key,label])=>{const v=checks[key]||{status:'unknown',message:'Not checked'};const state=v.status||'unknown';return `<div class="health-row"><div><strong>${escapeHtml(label)}</strong><p class="subtle">${escapeHtml(v.message||'No details available')}</p></div><span class="health-state ${escapeHtml(state)}">${escapeHtml(healthLabel(state))}</span></div>`}).join('');
  $('#health-card').innerHTML=`<strong>GalleryOS ${escapeHtml(report.version||'')}</strong><p class="subtle">Checked ${escapeHtml(fmt(report.checked_at))}. Timer status shows the latest recorded run, not a live TV or cloud-restore test.</p>${rows}`;
}
let healthLoading=false;
async function refreshHealth(){
  if(healthLoading)return;
  healthLoading=true;
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),18000);
  try{
    const response=await fetch('/api/health',{cache:'no-store',signal:controller.signal});
    if(!response.ok)throw new Error('Health request failed ('+response.status+')');
    renderHealth(await response.json());
  }catch(error){
    const detail=error.name==='AbortError'?'Status check timed out. Open System status again to retry.':error.message;
    $('#health-dot').className='health-indicator warning';
    $('#health-headline').textContent='System health unavailable';
    $('#health-subtitle').textContent=detail;
    $('#health-card').textContent=detail;
  }finally{clearTimeout(timeout);healthLoading=false}
}
let generationSettingsLoaded=false;
async function refreshGeneration(){
  try{
    const s=await api('/api/generation');
    if(!generationSettingsLoaded){
      $('#generation-frequency').value=s.settings.frequency;
      $('#excluded-birds').value=s.settings.excluded_birds.join('\n');
      generationSettingsLoaded=true;
    }
    const confidence=v=>Math.round(Number(v||0)*100)+'%';
    const last=s.last_accepted_bird,raw=s.latest_birdnet_detection;
    const acceptedText=last?`${last.name} — ${fmt(last.timestamp)}`:'No accepted birds in this collection yet';
    const rawText=raw?`${raw.name} — ${fmt(raw.timestamp)}`:'No detections in this collection yet';
    const rawNote=!raw?'No BirdNET-Go detections in this collection yet.'
      :raw.accepted?`Latest detection accepted · ${confidence(raw.confidence)} confidence`
      :raw.filter_reason==='rejected'?'Latest detection filtered · marked as rejected'
      :`Latest detection filtered · ${confidence(raw.confidence)} confidence (below ${confidence(s.minimum_confidence)} threshold)`;
    qa('.activity-accepted').forEach(el=>el.textContent=s.birdnet_status==='ok'?acceptedText:'BirdNET-Go unavailable');
    qa('.activity-latest').forEach(el=>el.textContent=s.birdnet_status==='ok'?rawText:'Unable to check detections');
    qa('.activity-note').forEach(el=>el.textContent=s.birdnet_status==='ok'
      ? `${rawNote} · Updated ${new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}`
      :`BirdNET-Go connection error: ${s.birdnet_error||'unknown'}`);
    const lines=[`Collecting since ${fmt(s.collecting_since)}`,`Next artwork: ${fmt(s.next_generation)}`,
      s.birdnet_status==='ok'?`${s.species_detected} species · ${s.detections_total} detections`: `BirdNET unavailable: ${s.birdnet_error}`,
      s.pending_delivery?`${s.pending_delivery} artwork(s) awaiting Frame delivery`:'Frame delivery queue clear'];
    if(s.last_result)lines.push(s.last_result);
    if(s.special_status)lines.push(s.special_status);
    if(s.last_error)lines.push(`Last generation error: ${s.last_error}`);
    $('#generation-status').textContent=lines.join(' · ');
  }catch(e){
    $('#generation-status').textContent=e.message;
    qa('.activity-accepted').forEach(el=>el.textContent='Could not check BirdNET-Go');
    qa('.activity-latest').forEach(el=>el.textContent='Could not check BirdNET-Go');
    qa('.activity-note').forEach(el=>el.textContent=e.message);
  }
}
$('#save-generation').onclick=async()=>{
  const msg=$('#generation-message');
  try{
    const terms=$('#excluded-birds').value.split(/\r?\n|,/).map(x=>x.trim()).filter(Boolean);
    await post('/api/generation/settings',{frequency:$('#generation-frequency').value,excluded_birds:terms});
    msg.textContent='Saved. BirdNET continues listening and the next artwork uses these settings.';
    await refreshGeneration();
  }catch(e){msg.textContent=e.message}
};
$('#generation-now').onclick=async()=>{
  const msg=$('#generation-message');
  try{await post('/api/generation/now');msg.textContent='Generation requested. It may take several minutes.';setTimeout(refreshGeneration,10000)}
  catch(e){msg.textContent=e.message}
};
$('#generation-style-test').onclick=async()=>{
  const msg=$('#generation-message'),button=$('#generation-style-test');
  const style=$('#generation-test-style').value;
  button.disabled=true;
  try{
    await post('/api/generation/style-test',{style});
    msg.textContent=style+' test requested. Reusing birds from the current artwork without resetting the daily schedule. This may take several minutes.';
    setTimeout(refreshGeneration,10000);
  }catch(e){msg.textContent=e.message}
  finally{button.disabled=false}
};
$('#create-backup').onclick=async()=>{const status=$('#system-action-status');try{status.textContent='Creating backup…';const result=await post('/api/backup',{});status.innerHTML=`Backup ready. <a href="${result.download_url}">Download backup</a>`;}catch(error){status.textContent=error.message;}};
$('#download-diagnostics').onclick=async()=>{const status=$('#system-action-status');try{status.textContent='Creating diagnostics…';const result=await post('/api/diagnostics',{});window.location.href=result.download_url;status.textContent='Diagnostics download ready.';}catch(error){status.textContent=error.message;}};

$('#use-display-hours').onchange=()=>{
  $('#display-hours-fields').classList.toggle('hidden',!$('#use-display-hours').checked);
};
$('#display-settings-form').onsubmit=async event=>{
  event.preventDefault();
  const status=$('#display-settings-status');
  try{
    status.textContent='Saving…';
    await post('/api/display/settings',{
      enabled:$('#display-enabled').checked,
      use_display_hours:$('#use-display-hours').checked,
      sleep_start:$('#sleep-start').value,
      wake_time:$('#wake-time').value,
      wake_for_overrides:$('#wake-for-overrides').checked,
      rotation:Number($('#display-rotation').value),
      fit_mode:$('#display-fit-mode').value,
      background:$('#display-background').value,
      transition:$('#display-transition').value,
      transition_seconds:{fade:1.1,slow_fade:2.5,cut:0}[$('#display-transition').value],
      poll_seconds:Number($('#display-poll-seconds').value)
    });
    status.textContent='Display settings saved.';
    await refresh();
  }catch(error){
    status.textContent=error.message;
  }
};

const st=new Date(Date.now()+3600000),en=new Date(Date.now()+7200000);['schedule-start','upload-start'].forEach(id=>$('#'+id).value=localIso(st));['schedule-end','upload-end'].forEach(id=>$('#'+id).value=localIso(en));$('#bird-date').max=localDateString();$('#bird-date').value=localDateString();refresh();refreshGeneration();refreshHealth();setInterval(refreshHealth,90000);setInterval(refreshDisplayOnly,15000);setInterval(refresh,60000);setInterval(refreshGeneration,60000);setInterval(()=>{if($('#birds').classList.contains('active')&&birdView==='current')refreshBirds()},15000);setInterval(()=>{if($('#birds').classList.contains('active')&&leaderboardPending)refreshLeaderboard()},6000);setInterval(()=>{if($('#birds').classList.contains('active'))refreshLeaderboard()},300000);
</script>
</body></html>'''


if __name__ == "__main__":
    build_display_page()
