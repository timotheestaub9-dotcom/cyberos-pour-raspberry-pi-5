"""La page que voient les appareils reliés au Wi-Fi du mode alerte. Un seul fichier, rien à télécharger ailleurs."""
HTML = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CyberOS alerte</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#05070d;color:#d6f6ff;font:17px/1.45 system-ui,sans-serif;padding-bottom:30px}
header{padding:14px 16px;border-bottom:2px solid #ff2a6d;font-weight:800;letter-spacing:2px;color:#ff2a6d}
header small{display:block;font-weight:400;letter-spacing:0;color:#9db8c8}
main{max-width:720px;margin:0 auto;padding:0 14px}nav{display:flex;gap:8px;margin:14px 0}
button,input,textarea{font:inherit;color:inherit;background:#0a101c;border:1px solid #24506f;border-radius:8px;padding:12px;width:100%}
button{cursor:pointer}nav button[aria-selected=true]{border-color:#ff2a6d;color:#ff7ba3}
.envoi{background:#ff2a6d;border-color:#ff2a6d;color:#05070d;font-weight:700}.gros{font-size:22px;padding:22px}
label{display:block;margin:12px 0 4px;color:#9db8c8;font-size:15px}textarea{min-height:84px;resize:vertical}
.m{border:1px solid #17324a;background:#0a101c;border-radius:8px;padding:10px 12px;margin:10px 0;overflow-wrap:anywhere;white-space:pre-wrap}
.m b{color:#00f0ff}.m small{color:#9db8c8}.m.sos{border:2px solid #ff2a6d}.m.sos b{color:#ff7ba3}.vu{color:#05ffa1}
h2{font-size:20px;margin:18px 0 6px}h3{font-size:17px;color:#ff7ba3;margin:16px 0 4px}ul{margin:0;padding-left:20px}li{margin:5px 0}
.g{text-align:left;margin:6px 0}#info{min-height:26px;margin:10px 0;color:#ffd319}[hidden]{display:none!important}
</style></head><body>
<header>CYBEROS · MODE ALERTE<small>Wi-Fi local. Il n'y a pas Internet ici.</small></header>
<main>
<nav role="tablist"><button role="tab" data-v="messages">Messages</button><button role="tab" data-v="sos">SOS</button><button role="tab" data-v="guides">Guides</button></nav>
<div id="info" role="status"></div>
<div id="qui"><label for="nom">Ton prénom</label><input id="nom" maxlength="30" autocomplete="given-name"></div>
<section id="messages"><label for="texte">Message pour tout le monde</label><textarea id="texte" maxlength="500"></textarea>
<button class="envoi" id="envoyer">Envoyer</button><div id="liste"></div></section>
<section id="sos" hidden><p>Ton SOS s'affiche en grand sur le deck et chez tous ceux qui sont connectés. <strong>Il n'appelle pas les secours :</strong> si tu as du réseau, appelle le 112.</p>
<label for="ou">Où es-tu, que se passe-t-il ?</label><textarea id="ou" maxlength="500"></textarea>
<button class="envoi gros" id="aide">J'AI BESOIN D'AIDE</button><p></p><button id="bien">Je vais bien</button></section>
<section id="guides" hidden></section>
</main><script src="/page.js"></script></body></html>
"""
JS = """'use strict';
const $ = i => document.getElementById(i), vues = ['messages', 'sos', 'guides'];
let rev = 0, perdu = 0, guides = null;
function el(t, txt, c) { const e = document.createElement(t); if (txt !== undefined) e.textContent = txt; if (c) e.className = c; return e; }
function info(t) { $('info').textContent = t; }
try { $('nom').value = localStorage.getItem('nom') || ''; } catch (e) {}
function voir(v) {
  vues.forEach(x => { $(x).hidden = x !== v; });
  $('qui').hidden = v === 'guides';
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-selected', b.dataset.v === v));
  if (v === 'guides') lireGuides();
}
document.querySelectorAll('nav button').forEach(b => { b.onclick = () => voir(b.dataset.v); });
function quand(s) { return s < 60 ? "à l'instant" : s < 3600 ? 'il y a ' + Math.floor(s / 60) + ' min' : s < 86400 ? 'il y a ' + Math.floor(s / 3600) + ' h' : 'il y a ' + Math.floor(s / 86400) + ' j'; }
function montre(d) {
  const l = $('liste'); l.textContent = '';
  if (!d.messages.length) l.append(el('p', 'Pas encore de message.'));
  d.messages.slice().reverse().forEach(m => {
    const e = el('div', undefined, m.sos ? 'm sos' : 'm');
    e.append(el('b', (m.sos ? 'SOS · ' : '') + m.nom), ' ', el('small', quand(d.maintenant - m.quand)), el('br'), m.texte);
    if (m.sos && m.vu) e.append(el('br'), el('span', '✓ Vu sur le deck', 'vu'));
    l.append(e);
  });
}
async function tour() {
  try {
    const r = await fetch('/etat?rev=' + rev), d = await r.json();
    if (perdu) { perdu = 0; info(''); }
    if (d.messages) { rev = d.rev; montre(d); }
  } catch (e) { if (++perdu === 3) info('Connexion perdue. Rapproche-toi du deck et reste sur son Wi-Fi.'); }
  setTimeout(tour, 3000);
}
async function envoie(texte, sos) {
  const nom = $('nom').value.trim();
  try { localStorage.setItem('nom', nom); } catch (e) {}
  info('Envoi…');
  try {
    const r = await fetch('/message', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nom, texte, sos }) });
    const d = await r.json();
    info(r.ok ? (sos ? 'SOS envoyé au deck.' : 'Envoyé.') : d.erreur);
    return r.ok;
  } catch (e) { info("Pas envoyé. Vérifie que tu es sur le Wi-Fi du deck, puis réessaie."); return false; }
}
$('envoyer').onclick = async () => { if (await envoie($('texte').value, false)) $('texte').value = ''; };
$('aide').onclick = async () => { if (await envoie($('ou').value, true)) $('ou').value = ''; };
$('bien').onclick = () => envoie('Je vais bien.', false);
async function lireGuides() {
  if (guides) return liste();
  try { guides = await (await fetch('/guides.json')).json(); liste(); } catch (e) { info('Guides pas encore chargés, réessaie.'); }
}
function liste() {
  const s = $('guides'); s.textContent = ''; s.append(el('p', guides.avertissement));
  guides.guides.forEach(g => { const b = el('button', g.titre, 'g'); b.onclick = () => ouvre(g); s.append(b); });
}
function ouvre(g) {
  const s = $('guides'), b = el('button', '‹ Tous les guides'); s.textContent = ''; b.onclick = liste; s.append(b, el('h2', g.titre));
  g.parties.forEach(p => { const u = el('ul'); p.lignes.forEach(x => u.append(el('li', x))); s.append(el('h3', p.titre), u); });
  scrollTo(0, 0);
}
voir('messages'); tour();
"""
