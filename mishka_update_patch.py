#!/usr/bin/env python3
"""Безопасный адресный патчер Mishka App.

Запуск: python mishka_update_patch.py --dir ПАПКА_ПРОЕКТА
Создаёт .bak-копии перед изменениями. Не заменяет всю игру.
"""
from __future__ import annotations
import argparse
import re
import shutil
from pathlib import Path

CRASH_PATCH = r'''
<!-- MISHKA UPDATE PATCH: smooth crash + fixed-point flight path -->
<script>
(function(){
  "use strict";
  if (window.__mishkaSmoothCrashPatch) return;
  window.__mishkaSmoothCrashPatch = true;
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  // Важно: берём потолок текущего раунда один раз; шкала не перескакивает
  // при смене x2/x5/x15, поэтому ракета больше не едет вниз и вверх.
  window.drawCrash = function(){
    if (typeof cctx === "undefined" || !cctx) return;
    var c = cctx, w = cW, h = cH;
    if (!(w > 0 && h > 0)) return;
    c.clearRect(0, 0, w, h);

    var bg = c.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, "#071329");
    bg.addColorStop(.52, "#102b55");
    bg.addColorStop(1, "#07152d");
    c.fillStyle = bg; c.fillRect(0, 0, w, h);
    var glow = c.createRadialGradient(w*.72, h*.18, 0, w*.72, h*.18, w*.7);
    glow.addColorStop(0, "rgba(71,153,255,.19)");
    glow.addColorStop(1, "rgba(71,153,255,0)");
    c.fillStyle = glow; c.fillRect(0, 0, w, h);

    if (typeof crStars !== "undefined") {
      crStars.forEach(function(s){
        s.x -= (s.z || .5) * (crPhase === "fly" ? 1.2 : .35);
        if (s.x < -3) s.x = w + 3;
        c.globalAlpha = .25 + .55 * Math.abs(Math.sin(s.p || 0));
        c.fillStyle = "#e7f4ff";
        c.beginPath(); c.arc(s.x, s.y, s.r || 1, 0, Math.PI*2); c.fill();
      });
      c.globalAlpha = 1;
    }

    var gx = w*.105, right = w*.955, top = h*.18, bottom = h*.86;
    var cap = 25;
    if (typeof crSched !== "undefined" && crSched && typeof crSeenIdx !== "undefined") {
      var round = crSched.find(function(x){ return x.idx === crSeenIdx; });
      if (round && Number(round.mult) > 1) cap = Number(round.mult);
    }
    var ended = typeof crBoomAnim !== "undefined" && crBoomAnim > 0;
    var shown = ended ? Number(crBoomX || crMult || 1.01) : Number(crMult || 1.01);
    shown = clamp(shown, 1.01, Math.max(1.01, cap));
    var den = Math.log(Math.max(1.02, cap));
    var p = clamp(Math.log(Math.max(1.01, shown)) / den, 0, 1);
    // В фиксированной шкале координаты монотонны на протяжении всего раунда.
    var sx = gx, sy = bottom;
    var ex = gx + (right-gx) * (.035 + .91*p);
    var ey = bottom - (bottom-top) * (.035 + .91*p);
    if (crPhase !== "fly" && !ended) { ex = gx + 3; ey = bottom - 3; }
    var cx = sx + (ex-sx)*.56;
    var cy = sy - (sy-ey)*.20;

    // Сетка и подписи используют тот же фиксированный масштаб.
    c.lineWidth = 1;
    c.font = "800 11px Segoe UI, sans-serif";
    c.textAlign = "right"; c.textBaseline = "middle";
    [1, 2, 5, 10, 25].forEach(function(v){
      if (v > cap*1.001) return;
      var q = Math.log(v)/den;
      var yy = bottom-(bottom-top)*q;
      c.strokeStyle = "rgba(180,214,255,.13)";
      c.setLineDash([4,5]); c.beginPath(); c.moveTo(gx,yy); c.lineTo(right,yy); c.stroke(); c.setLineDash([]);
      c.fillStyle = "rgba(231,242,255,.82)";
      c.fillText("×"+String(v).replace(".", ","), gx-7, yy);
    });
    for (var i=0;i<5;i++) {
      var xx=gx+(right-gx)*i/4;
      c.strokeStyle="rgba(180,214,255,.075)";
      c.beginPath(); c.moveTo(xx,top); c.lineTo(xx,bottom); c.stroke();
    }

    if (crPhase === "fly" || ended) {
      var line = ended ? "#ff7373" : (shown < 2 ? "#63c7ff" : shown < 5 ? "#50e39a" : shown < 15 ? "#ffd166" : "#ff718a");
      var area = c.createLinearGradient(0, top, 0, bottom);
      area.addColorStop(0, ended ? "rgba(255,100,100,.20)" : "rgba(69,174,255,.20)");
      area.addColorStop(1, "rgba(69,174,255,0)");
      c.fillStyle=area; c.beginPath(); c.moveTo(sx,sy); c.quadraticCurveTo(cx,cy,ex,ey); c.lineTo(ex,bottom); c.closePath(); c.fill();
      c.lineCap="round"; c.strokeStyle=ended ? "rgba(255,100,100,.30)" : "rgba(56,189,248,.32)";
      c.lineWidth=11; c.beginPath(); c.moveTo(sx,sy); c.quadraticCurveTo(cx,cy,ex,ey); c.stroke();
      c.strokeStyle=line; c.lineWidth=3.5; c.beginPath(); c.moveTo(sx,sy); c.quadraticCurveTo(cx,cy,ex,ey); c.stroke();
    }

    if (typeof crAutoOn !== "undefined" && crAutoOn && typeof crPlaced !== "undefined" && crPlaced && crAutoX > 1.01 && crAutoX <= cap) {
      var ap=clamp(Math.log(crAutoX)/den,0,1), ay=bottom-(bottom-top)*ap;
      c.strokeStyle=crCashed ? "#4ade80" : "#ffd54a"; c.lineWidth=1.5; c.setLineDash([5,5]);
      c.beginPath(); c.moveTo(gx,ay); c.lineTo(right,ay); c.stroke(); c.setLineDash([]);
    }

    // Ракета всегда находится на конце нарисованной кривой; её координаты
    // также использует штатный эффект кэшаута.
    window.crRocketX = ex; window.crRocketY = ey;
    if (ended) {
      var rr=14+Math.min(42, (Number(crBoomT)||0)*1.5);
      c.strokeStyle="rgba(255,220,155,.8)"; c.lineWidth=2;
      c.beginPath(); c.arc(ex,ey,rr,0,Math.PI*2); c.stroke();
      if (typeof crShards !== "undefined") crShards.forEach(function(s){
        c.globalAlpha=clamp((s.l||0)/70,0,1); c.fillStyle=s.c||"#ffd54a"; c.fillRect(s.x-2,s.y-2,4,4);
      });
      c.globalAlpha=1;
    } else {
      var angle=Math.atan2(ey-cy,ex-cx);
      var scale=clamp(h/230, .85, 1.25);
      c.save(); c.translate(ex,ey); c.rotate(angle); c.scale(scale,scale);
      var flame=c.createLinearGradient(-15,0,-48,0);
      flame.addColorStop(0,"#fff3b0"); flame.addColorStop(.45,"#62d5ff"); flame.addColorStop(1,"rgba(98,213,255,0)");
      c.fillStyle=flame; c.beginPath(); c.moveTo(-12,-5); c.quadraticCurveTo(-31,0,-48,0); c.quadraticCurveTo(-31,5,-12,5); c.closePath(); c.fill();
      c.fillStyle="#2563eb"; c.beginPath(); c.moveTo(-7,-5); c.lineTo(-18,-13); c.lineTo(-13,-3); c.closePath(); c.fill();
      c.beginPath(); c.moveTo(-7,5); c.lineTo(-18,13); c.lineTo(-13,3); c.closePath(); c.fill();
      var body=c.createLinearGradient(0,-8,0,8); body.addColorStop(0,"#fff"); body.addColorStop(.52,"#c5edff"); body.addColorStop(1,"#48a9ed");
      c.fillStyle=body; c.beginPath(); c.moveTo(-14,-7); c.quadraticCurveTo(5,-10,20,0); c.quadraticCurveTo(5,10,-14,7); c.closePath(); c.fill();
      c.fillStyle="#fbbf24"; c.beginPath(); c.moveTo(14,-4); c.quadraticCurveTo(27,0,31,0); c.quadraticCurveTo(27,0,14,4); c.closePath(); c.fill();
      c.fillStyle="#15304a"; c.beginPath(); c.arc(2,0,3.3,0,Math.PI*2); c.fill();
      c.strokeStyle="#fff"; c.lineWidth=1.2; c.stroke(); c.restore();
    }
    if (typeof crFloat !== "undefined" && crFloat && crFloat.l > 0) {
      c.globalAlpha=clamp(crFloat.l/30,0,1); c.fillStyle="#ffd54a"; c.font="900 18px Segoe UI, sans-serif"; c.textAlign="center";
      c.fillText(crFloat.txt,ex,ey-25); c.globalAlpha=1;
    }
    var multEl=document.getElementById("cr-mult");
    if (multEl) multEl.style.setProperty("text-shadow", ended ? "0 0 24px rgba(255,100,100,.8)" : "0 0 22px rgba(100,190,255,.65)", "important");
  };
})();
</script>
<!-- /MISHKA UPDATE PATCH -->
'''


def line_of(text: str, needle: str) -> int:
    pos = text.find(needle)
    return text.count("\n", 0, pos) + 1 if pos >= 0 else -1


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: ожидалась 1 точка замены, найдено {count}; файл оставлен без изменений")
    print(f"{label}: строка {line_of(text, old)}")
    return text.replace(old, new, 1)


def write_with_backup(path: Path, data: str) -> None:
    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(data, encoding="utf-8")
    print(f"  записан {path.name}; резервная копия: {path.name}.bak")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=".", help="папка, где лежат bot.py, index.html и requirements.txt")
    args = ap.parse_args()
    root = Path(args.dir).resolve()
    bot_path, html_path, req_path = root/"bot.py", root/"index.html", root/"requirements.txt"
    for p in (bot_path, html_path, req_path):
        if not p.is_file():
            raise SystemExit(f"Не найден файл: {p}")

    bot = bot_path.read_text(encoding="utf-8")
    token_re = re.compile(r"(?m)^BOT_TOKEN\s*=\s*(['\"]).*?\1\s*$")
    matches = list(token_re.finditer(bot))
    if len(matches) != 1:
        raise SystemExit(f"BOT_TOKEN: ожидалась одна строка с токеном, найдено {len(matches)}; ничего не изменено")
    print(f"bot.py: строка {bot.count(chr(10), 0, matches[0].start())+1} — токен переведён на переменную окружения")
    bot = token_re.sub('BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()\nif not BOT_TOKEN:\n    raise RuntimeError("Set BOT_TOKEN in the hosting environment; never hardcode it")', bot, count=1)

    old_photo = 'img_hd = img.resize((1200, 930), Image.Resampling.LANCZOS)'
    bot = replace_once(bot, old_photo, 'img_hd = img  # 1600x1240 Retina PNG; do not downsample before Telegram upload', "HD-карточки канала")

    old_done = '            if self.path.startswith("/api/requests/done"):\n                rid = data.get("id")'
    new_done = ('            if self.path.startswith("/api/requests/done"):\n'
                '                admin_user = validate_init_data(data.get("initData", ""))\n'
                '                if not admin_user or int(admin_user.get("id", 0) or 0) != ADMIN_ID:\n'
                '                    self._reply(401, b\'{"ok": false, "error": "admin_auth"}\')\n'
                '                    return\n'
                '                rid = data.get("id")')
    bot = replace_once(bot, old_done, new_done, "защита изменения заявок")

    old_get = ('            elif self.path.startswith("/api/requests"):\n'
               '                with LOCK:\n'
               '                    lst = list(REQUESTS)\n'
               '                self._reply(200, json.dumps({"ok": True, "list": lst}, ensure_ascii=False).encode("utf-8"))')
    new_get = ('            elif self.path.startswith("/api/requests"):\n'
               '                init_data = self.headers.get("X-Telegram-Init-Data", "")\n'
               '                admin_user = validate_init_data(init_data)\n'
               '                if not admin_user or int(admin_user.get("id", 0) or 0) != ADMIN_ID:\n'
               '                    self._reply(401, b\'{"ok": false, "error": "admin_auth"}\')\n'
               '                    return\n'
               '                with LOCK:\n'
               '                    lst = list(REQUESTS)\n'
               '                self._reply(200, json.dumps({"ok": True, "list": lst}, ensure_ascii=False).encode("utf-8"))')
    bot = replace_once(bot, old_get, new_get, "защита списка заявок")
    old_cors = 'self.send_header("Access-Control-Allow-Headers", "Content-Type")'
    new_cors = 'self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Telegram-Init-Data")'
    bot = replace_once(bot, old_cors, new_cors, "CORS для Telegram initData")

    html = html_path.read_text(encoding="utf-8")
    old_api_get = 'async function apiGet(ep){try{const r=await fetch(API+ep);return await r.json()}catch(e){return null}}'
    new_api_get = 'async function apiGet(ep){try{const r=await fetch(API+ep,{headers:{"X-Telegram-Init-Data":tg.initData||""}});return await r.json()}catch(e){return null}}'
    html = replace_once(html, old_api_get, new_api_get, "авторизованный запрос заявок из Mini App")
    old_done_js = "apiPost('/api/requests/done',{id:id,mode:'auto'})"
    new_done_js = "apiPost('/api/requests/done',{initData:tg.initData||'',id:id,mode:'auto'})"
    html = replace_once(html, old_done_js, new_done_js, "initData для автоподарка")
    old_done2_js = "apiPost('/api/requests/done',{id:id,cancel:!!cancel})"
    new_done2_js = "apiPost('/api/requests/done',{initData:tg.initData||'',id:id,cancel:!!cancel})"
    html = replace_once(html, old_done2_js, new_done2_js, "initData для обработки заявки")
    marker = "<!-- MISHKA UPDATE PATCH: smooth crash + fixed-point flight path -->"
    if marker not in html:
        if html.count("</body>") != 1:
            raise SystemExit("index.html: ожидался ровно один </body>; HTML не изменён")
        html = html.replace("</body>", CRASH_PATCH + "\n</body>", 1)
        print(f"index.html: строка {line_of(html, marker)} — добавлен монотонный рендер краша")
    else:
        print("index.html: патч плавного краша уже установлен")

    req = req_path.read_text(encoding="utf-8")
    if not re.search(r"(?im)^\s*pillow(?:\s*[<=>~!].*)?$", req):
        req = req.rstrip() + "\nPillow>=10.0.0\n"
        print("requirements.txt: добавлен Pillow (нужен для генератора PNG-карточек)")
    else:
        print("requirements.txt: Pillow уже указан")

    write_with_backup(bot_path, bot)
    write_with_backup(html_path, html)
    write_with_backup(req_path, req)
    print("\nГотово. Перед перезапуском задайте в Amvera переменную BOT_TOKEN с НОВЫМ токеном от BotFather.")

if __name__ == "__main__":
    main()
