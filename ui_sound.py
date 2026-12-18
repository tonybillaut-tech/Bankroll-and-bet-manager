import streamlit as st

_JS_BEEP = (
    "if(!window._ssSoundV7){window._ssSoundV7=true;window._ssLastBeep=0;"
    "const beep=(notes)=>{if(window.localStorage&&window.localStorage.getItem('ss_muted')==='1')return;"
    "const nowMs=Date.now();if(nowMs-window._ssLastBeep<280)return;window._ssLastBeep=nowMs;"
    "const C=window.AudioContext||window.webkitAudioContext;if(!C)return;"
    "if(!window._ssCtx)window._ssCtx=new C();if(window._ssCtx.state==='suspended')window._ssCtx.resume();"
    "const c=window._ssCtx,n=c.currentTime;notes.forEach(([f,d,u])=>{const o=c.createOscillator(),g=c.createGain();"
    "o.type='triangle';o.frequency.setValueAtTime(f,n+d);g.gain.setValueAtTime(0.001,n+d);"
    "g.gain.exponentialRampToValueAtTime(0.22,n+d+0.015);g.gain.exponentialRampToValueAtTime(0.001,n+d+u);"
    "o.connect(g);g.connect(c.destination);o.start(n+d);o.stop(n+d+u+0.02);});};"
    "document.addEventListener('click',(e)=>{const el=e.target&&e.target.closest?e.target.closest('button,[data-testid=\"stBaseButton-primary\"],[data-testid=\"stBaseButton-secondary\"],[data-testid=\"stFormSubmitButton\"] button'):null;"
    "if(!el)return;const t=(el.innerText||el.textContent||'').replace(/\\uFE0F/g,'').trim();"
    "if(t.includes('Effets sonores')||t.includes('Sound effects')){const m=t.includes('Activés')||t.includes('On (mute)');"
    "if(window.localStorage)window.localStorage.setItem('ss_muted',m?'1':'0');if(!m)beep([[587.33,0,0.12],[880,0.09,0.22]]);return;}"
    "if(t.includes('\\u{1F5D1}')||/suppr|retirer|effacer|delete|remove|del\\./i.test(t))beep([[340,0,0.13],[210,0.10,0.24]]);"
    "else if(/lancer|analyse|analysis|duel|tournoi|tournament|affiner|run|start/i.test(t)&&!t.startsWith('\\u26BD'))beep([[440,0,0.09],[660,0.08,0.16]]);"
    "else if(/valider|place bet|settle|submit|\\u25B6|\\u{1F4E5}|\\u2705|\\u274C/iu.test(t))beep([[587.33,0,0.13],[880,0.10,0.26]]);"
    "else if(/ajouter|add to/i.test(t))beep([[523.25,0,0.09],[659.25,0.07,0.14]]);},true);}"
)

def inject_sound_script():
    gif_1x1 = "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    st.markdown(f'<img src="data:image/gif;base64,{gif_1x1}" style="display:none" onload="{_JS_BEEP}">', unsafe_allow_html=True)
