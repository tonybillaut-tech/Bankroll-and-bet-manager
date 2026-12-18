import logging
import streamlit.components.v1 as components

logging.getLogger("streamlit.deprecation_util").setLevel(logging.ERROR)

def inject_sound_script():
    components.html("""<script>
    try {
      const win = window.parent, doc = win.document;
      if (!doc._ssSoundV7) {
        doc._ssSoundV7 = true; win._ssLastBeep = 0;
        const beep = (notes) => {
          if (win.localStorage && win.localStorage.getItem('ss_muted') === '1') return;
          const nowMs = Date.now(); if (nowMs - win._ssLastBeep < 280) return; win._ssLastBeep = nowMs;
          const C = win.AudioContext || win.webkitAudioContext; if (!C) return;
          if (!win._ssCtx) win._ssCtx = new C(); if (win._ssCtx.state === 'suspended') win._ssCtx.resume();
          const c = win._ssCtx, n = c.currentTime;
          notes.forEach(([f, d, u]) => {
            const o = c.createOscillator(), g = c.createGain();
            o.type = 'triangle'; o.frequency.setValueAtTime(f, n + d);
            g.gain.setValueAtTime(0.001, n + d);
            g.gain.exponentialRampToValueAtTime(0.22, n + d + 0.015);
            g.gain.exponentialRampToValueAtTime(0.001, n + d + u);
            o.connect(g); g.connect(c.destination); o.start(n + d); o.stop(n + d + u + 0.02);
          });
        };
        doc.addEventListener('click', (e) => {
          const el = e.target && e.target.closest ? e.target.closest('button, [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"], [data-testid="stFormSubmitButton"] button') : null;
          if (!el) return;
          const t = (el.innerText || el.textContent || '').replace(/\\uFE0F/g, '').trim();
          if (t.includes('Effets sonores') || t.includes('Sound effects')) {
            const m = t.includes('Activés') || t.includes('On (mute)');
            if (win.localStorage) win.localStorage.setItem('ss_muted', m ? '1' : '0');
            if (!m) beep([[587.33, 0, 0.12], [880, 0.09, 0.22]]);
            return;
          }
          if (t.includes('\\u{1F5D1}') || /suppr|retirer|effacer|delete|remove|del\\./i.test(t)) beep([[340, 0, 0.13], [210, 0.10, 0.24]]);
          else if (/lancer|analyse|analysis|duel|tournoi|tournament|affiner|run|start/i.test(t) && !t.startsWith('\\u26BD')) beep([[440, 0, 0.09], [660, 0.08, 0.16]]);
          else if (/valider|place bet|settle|submit|\\u25B6|\\u{1F4E5}|\\u2705|\\u274C/iu.test(t)) beep([[587.33, 0, 0.13], [880, 0.10, 0.26]]);
          else if (/ajouter|add to/i.test(t)) beep([[523.25, 0, 0.09], [659.25, 0.07, 0.14]]);
        }, true);
      }
    } catch(e) {}
    </script>""", height=0)

