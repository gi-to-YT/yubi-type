// Play ストア用の画像を作る：node _store/shots.js（ゆびタイプのフォルダーで python3 -m http.server 8766 を動かしておく）
// スクリーンショットは 360×640 を3倍にして 1080×1920、フィーチャー グラフィックは 1024×500
const { chromium } = require('playwright');
const path = require('path');
const OUT = __dirname, URL = 'http://127.0.0.1:8766/index.html';
const day = n => { const d = new Date(); d.setDate(d.getDate() - n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
(async () => {
  const b = await chromium.launch();
  const seed = {
    'yubi:welcomeOff':true, 'yubi:nick':'ゆび', 'yubi:settings':{ kb:'flick', guide:true },
    'yubi:days':[6, 5, 4, 3, 2, 1, 0].map(day),
    'yubi:icon':'指|shu|ci|br',
    'yubi:meta':{ k:37 },
    'yubi:zukan':{ m:{ '誤字スライム':{ s:9, b:9 }, '押し間違いガニ':{ s:5, b:5 }, '脱字コウモリ':{ s:4, b:4 }, '誤変換キノコ':{ s:6, b:5 }, '読み違え大王':{ s:3, b:2 },
      '二度打ちモグラ':{ s:3, b:3 }, '濁点ゴーレム':{ s:2, b:1 }, '見落としメダマ':{ s:2, b:2 } }, p:{ crit:3, armor:2, mark:1 } }
  };
  const mk = async () => {
    const ctx = await b.newContext({ viewport:{ width:360, height:640 }, deviceScaleFactor:3, hasTouch:true, isMobile:true });
    await ctx.route(/googlesyndication|shinobi|gstatic\.com\/firebasejs/, r => r.abort());
    await ctx.addInitScript(s => {
      try { for (const [k, v] of Object.entries(s)) localStorage.setItem(k, JSON.stringify(v)); } catch(e) {}
      const names = ['しずく', 'はやて', 'もちこ', 'ゆび', 'つばめ', 'あおい', 'こはる', 'みなと'];
      window.__yubiRankBackend = async () => ({ named:true, canWrite:true, async submit(){ return 'saved'; },
        async fetch(key){ const dg = /dungeon|monster/.test(key); const rows = names.map((n, i) => ({ id:'u' + i, name:n, s:dg ? [23, 21, 19, 18, 16, 15, 13, 12][i] : 412 - i * 23, s2:dg ? 318 - i * 17 : 98, a:98, t:'2026-12-22', place:i + 1, me:n === 'ゆび' })); return { rows, meRow:rows[3], total:128 }; } });
    }, seed);
    const p = await ctx.newPage(); await p.goto(URL); await p.waitForTimeout(1200); return p;
  };
  const shot = (p, n) => p.screenshot({ path:path.join(OUT, n) });
  // 1. ホーム
  let p = await mk(); await shot(p, 'shot-1-home.png');
  // 2. モンスター戦（テンキー）
  await p.click('[data-door="monster"]'); await p.waitForTimeout(300); await p.click('#courses [data-course="words"]'); await p.waitForTimeout(1600);
  await p.waitForTimeout(1200); await shot(p, 'shot-2-monster.png');
  await p.context().close();
  // 3. 図鑑
  p = await mk(); await p.click('#openZukan'); await p.waitForTimeout(500); await p.evaluate(() => window.scrollTo(0, 360)); await p.waitForTimeout(300); await shot(p, 'shot-3-zukan.png');
  // 4. ランキング
  await p.click('#zukanBack'); await p.click('#openRank'); await p.waitForTimeout(900); await shot(p, 'shot-4-rank.png');
  // 5. 対戦
  await p.click('#rankBack'); await p.click('#openVs'); await p.waitForTimeout(800); await shot(p, 'shot-5-vs.png');
  await p.context().close();
  // フィーチャー グラフィック
  const fp = await (await b.newContext({ viewport:{ width:1024, height:500 } })).newPage();
  const img = n => 'data:image/png;base64,' + require('fs').readFileSync(path.join(OUT, n)).toString('base64');
  await fp.setContent(`<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@800&family=Zen+Kaku+Gothic+New:wght@700&display=swap">
<style>body{margin:0;width:1024px;height:500px;overflow:hidden;background:#EFE7D6;font-family:"Zen Kaku Gothic New",sans-serif;color:#1D1A16;position:relative}
.t{position:absolute;left:64px;top:118px}
h1{margin:0;font:800 104px/1 "Shippori Mincho B1",serif;letter-spacing:.02em}
.s{margin-top:22px;font-size:30px;font-weight:700}
.k{margin-top:18px;display:flex;gap:10px}.k span{border:2px solid #1D1A16;padding:6px 14px;font-size:20px;font-weight:700}
.k span.r{background:#C0412A;border-color:#C0412A;color:#fff}
.ph{position:absolute;top:34px;width:228px;height:405px;border-radius:26px;border:7px solid #1D1A16;overflow:hidden;background:#fff;box-shadow:0 18px 40px rgba(0,0,0,.18)}
.ph img{width:100%;display:block}</style></head><body>
<div class="t"><h1>ゆびタイプ</h1><div class="s">指で打つ、日本語タイピング</div><div class="k"><span class="r">モンスター戦</span><span>対戦</span><span>毎日のダンジョン</span></div></div>
<div class="ph" style="left:612px;transform:rotate(-4deg)"><img src="${img('shot-1-home.png')}"></div>
<div class="ph" style="left:772px;top:56px;transform:rotate(5deg)"><img src="${img('shot-2-monster.png')}"></div>
</body></html>`);
  await fp.waitForTimeout(1500); await fp.screenshot({ path:path.join(OUT, 'feature.png') });
  await b.close(); console.log('done');
})();
