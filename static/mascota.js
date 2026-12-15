/* PrimerPaso - Mascota "dot" en canvas 2D (sin dependencias).
 * API (docs/CONTRATOS.md, sección 1):
 *   const m = new Mascota(el, { variante: "paso" | "entrevista", tamano: 220 });
 *   m.agente = 0..1; m.usuario = 0..1; m.simulado = bool;
 *   m.estado("inactivo" | "escuchando" | "pensando" | "hablando" | "celebrando");
 *   m.destruir();
 */
(function (global) {
  "use strict";

  var TAU = Math.PI * 2;
  var ESTADOS = ["inactivo", "escuchando", "pensando", "hablando", "celebrando"];

  var PALETAS = {
    paso: {
      centro: "#e8fbff", medio: "#38d6ff", borde: "#1f6bff", sombra: "#0b2a8f",
      glow: "56,190,255", onda: "80,200,255", pupila: "#0a1a3d", chispa: ["#9ff3ff", "#ffffff", "#5cc8ff", "#ffe27a"]
    },
    entrevista: {
      centro: "#fff0fd", medio: "#d36bff", borde: "#8a2cff", sombra: "#3d0d7a",
      glow: "190,90,255", onda: "220,120,255", pupila: "#22093f", chispa: ["#ffd1fb", "#ffffff", "#c77dff", "#ff7ad9"]
    }
  };
  var VERDE = "52,230,150";

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function lerp(a, b, k) { return a + (b - a) * k; }
  function num(v) { v = +v; return isFinite(v) ? clamp(v, 0, 1) : 0; }

  function Mascota(contenedor, opciones) {
    if (!(this instanceof Mascota)) return new Mascota(contenedor, opciones);
    opciones = opciones || {};
    this.variante = opciones.variante === "entrevista" ? "entrevista" : "paso";
    this.tamano = +opciones.tamano > 0 ? +opciones.tamano : 220;
    this.agente = 0;
    this.usuario = 0;
    this.simulado = false;

    this._pal = PALETAS[this.variante];
    this._base = "inactivo";       // estado al que se vuelve tras celebrar
    this._estado = "inactivo";
    this._celebraIni = -1;
    this._ag = 0; this._us = 0;    // niveles suavizados
    this._habla = 0;               // 0..1 mezcla "hablando"
    this._escucha = 0; this._piensa = 0;
    this._ondas = []; this._chispas = [];
    this._ultOnda = 0; this._ultOndaU = 0;
    this._mira = { x: 0, y: 0 }; this._miraObj = { x: 0, y: 0 };
    this._raton = null; this._ratonT = -1e9;
    this._parpadeo = 0; this._proxParpadeo = 0; this._dobleParpadeo = false;
    this._t0 = -1; this._tPrev = 0;
    this._vivo = true;

    var mm = global.matchMedia ? global.matchMedia("(prefers-reduced-motion: reduce)") : null;
    this._reducido = !!(mm && mm.matches);
    var self = this;
    if (mm) {
      this._onMM = function (e) { self._reducido = !!e.matches; };
      if (mm.addEventListener) mm.addEventListener("change", this._onMM);
      else if (mm.addListener) mm.addListener(this._onMM);
      this._mm = mm;
    }

    // Canvas: el lienzo es más grande que el cuerpo para dejar espacio a ondas y glow.
    var doc = global.document;
    var cv = doc.createElement("canvas");
    cv.className = "mascota-canvas";
    cv.setAttribute("role", "img");
    cv.setAttribute("aria-label", this.variante === "entrevista" ? "Entrevistadora" : "Paso, tu asistente");
    cv.style.width = this.tamano + "px";
    cv.style.height = this.tamano + "px";
    cv.style.display = "block";
    this._dpr = Math.min(global.devicePixelRatio || 1, 3);
    cv.width = Math.round(this.tamano * this._dpr);
    cv.height = Math.round(this.tamano * this._dpr);
    this.canvas = cv;
    this._ctx = cv.getContext("2d");
    if (contenedor && contenedor.appendChild) contenedor.appendChild(cv);

    this._onMove = function (e) { self._raton = { x: e.clientX, y: e.clientY }; self._ratonT = self._ahora(); };
    if (global.addEventListener) global.addEventListener("pointermove", this._onMove, { passive: true });

    this._loop = function (t) { self._frame(t); };
    this._raf = global.requestAnimationFrame(this._loop);
  }

  Mascota.prototype._ahora = function () {
    return global.performance && performance.now ? performance.now() : Date.now();
  };

  Mascota.prototype.estado = function (nombre) {
    if (ESTADOS.indexOf(nombre) < 0) return this._estado;
    if (nombre === "celebrando") {
      this._celebraIni = -1; // se fija en el próximo frame
      this._estado = "celebrando";
      this._celebrarPendiente = true;
    } else {
      this._base = nombre;
      if (this._estado !== "celebrando") this._estado = nombre;
    }
    return this._estado;
  };

  Mascota.prototype.destruir = function () {
    this._vivo = false;
    if (this._raf != null && global.cancelAnimationFrame) global.cancelAnimationFrame(this._raf);
    this._raf = null;
    if (global.removeEventListener) global.removeEventListener("pointermove", this._onMove);
    if (this._mm && this._onMM) {
      if (this._mm.removeEventListener) this._mm.removeEventListener("change", this._onMM);
      else if (this._mm.removeListener) this._mm.removeListener(this._onMM);
    }
    if (this.canvas && this.canvas.parentNode) this.canvas.parentNode.removeChild(this.canvas);
  };

  // ---------------------------------------------------------------- frame
  Mascota.prototype._frame = function (t) {
    if (!this._vivo) return;
    this._raf = global.requestAnimationFrame(this._loop);
    if (typeof t !== "number") t = this._ahora();
    if (this._t0 < 0) { this._t0 = t; this._tPrev = t; this._proxParpadeo = t + 1500 + Math.random() * 2000; }
    var dt = clamp((t - this._tPrev) / 1000, 0, 0.05);
    this._tPrev = t;
    var s = (t - this._t0) / 1000; // segundos
    var red = this._reducido;

    // Celebración: dura 1,5 s y vuelve al estado base.
    if (this._celebrarPendiente) { this._celebrarPendiente = false; this._celebraIni = s; this._lanzarChispas(); }
    var celebra = 0;
    if (this._estado === "celebrando") {
      var pc = (s - this._celebraIni) / 1.5;
      if (pc >= 1) { this._estado = this._base; } else celebra = pc;
    }
    var enCelebracion = this._estado === "celebrando";

    // Niveles suavizados (ataque rápido, caída lenta).
    var objA = num(this.agente);
    if (this.simulado) objA = Math.max(objA, clamp(0.32 + 0.3 * Math.sin(s * 14.3) * Math.sin(s * 6.7) + 0.12 * Math.sin(s * 23), 0, 1));
    this._ag = lerp(this._ag, objA, objA > this._ag ? 0.45 : 0.12);
    this._us = lerp(this._us, num(this.usuario), num(this.usuario) > this._us ? 0.45 : 0.1);

    var habla = this._estado === "hablando" || num(this.agente) > 0.05 || this.simulado;
    var k = 1 - Math.pow(0.002, dt); // suavizado independiente del framerate
    this._habla = lerp(this._habla, habla ? 1 : 0, k);
    this._escucha = lerp(this._escucha, (this._estado === "escuchando" && !habla) ? 1 : 0, k);
    this._piensa = lerp(this._piensa, (this._estado === "pensando" && !habla) ? 1 : 0, k);

    this._actualizarMirada(t, s);
    this._actualizarParpadeo(t);
    this._actualizarOndas(s, dt, red);
    this._actualizarChispas(dt);
    this._dibujar(s, celebra, enCelebracion, red);
  };

  Mascota.prototype._actualizarMirada = function (t, s) {
    var obj = { x: 0, y: 0 };
    if (this._piensa > 0.5) {
      obj.x = 0.55 * Math.sin(s * 0.9); obj.y = -0.85;
    } else if (this._raton && t - this._ratonT < 4000 && this.canvas.getBoundingClientRect) {
      var r = this.canvas.getBoundingClientRect();
      var dx = this._raton.x - (r.left + r.width / 2), dy = this._raton.y - (r.top + r.height / 2);
      var d = Math.sqrt(dx * dx + dy * dy) || 1, f = clamp(d / 300, 0, 1);
      obj.x = dx / d * f; obj.y = dy / d * f;
    } else if (this._escucha > 0.5) {
      obj.x = 0; obj.y = 0.1;
    } else {
      // Mirada ociosa: pequeños vistazos.
      obj.x = 0.35 * Math.sin(s * 0.37) * Math.sin(s * 0.13); obj.y = 0.15 * Math.sin(s * 0.21);
    }
    this._mira.x = lerp(this._mira.x, obj.x, 0.12);
    this._mira.y = lerp(this._mira.y, obj.y, 0.12);
  };

  Mascota.prototype._actualizarParpadeo = function (t) {
    if (t >= this._proxParpadeo) {
      var p = (t - this._proxParpadeo) / 160; // 160 ms por parpadeo
      if (p >= 1) {
        this._parpadeo = 0;
        if (!this._dobleParpadeo && Math.random() < 0.2) { this._dobleParpadeo = true; this._proxParpadeo = t + 90; }
        else { this._dobleParpadeo = false; this._proxParpadeo = t + 3000 + Math.random() * 3000; }
      } else this._parpadeo = Math.sin(p * Math.PI);
    }
  };

  Mascota.prototype._actualizarOndas = function (s, dt, red) {
    var i, o;
    if (!red) {
      // Ondas del personaje al hablar: más frecuentes y fuertes con más volumen.
      if (this._habla > 0.4 && s - this._ultOnda > 0.42 - this._ag * 0.25 && this._ag > 0.08) {
        this._ondas.push({ r: 1.0, a: 0.25 + this._ag * 0.55, v: 0.55 + this._ag * 0.5, c: this._pal.onda, w: 1.5 + this._ag * 2 });
        this._ultOnda = s;
      }
      // Ondas verdes cuando el usuario habla.
      if (this._escucha > 0.4 && this._us > 0.12 && s - this._ultOndaU > 0.5 - this._us * 0.25) {
        this._ondas.push({ r: 1.12, a: 0.2 + this._us * 0.5, v: 0.45 + this._us * 0.4, c: VERDE, w: 1.2 + this._us * 1.5 });
        this._ultOndaU = s;
      }
    }
    for (i = this._ondas.length - 1; i >= 0; i--) {
      o = this._ondas[i];
      o.r += o.v * dt;
      o.a -= dt * 0.55;
      if (o.a <= 0 || o.r > 2.2) this._ondas.splice(i, 1);
    }
    if (this._ondas.length > 24) this._ondas.splice(0, this._ondas.length - 24);
  };

  Mascota.prototype._lanzarChispas = function () {
    var n = this._reducido ? 8 : 26;
    for (var i = 0; i < n; i++) {
      var ang = Math.random() * TAU, vel = 0.6 + Math.random() * 1.1;
      this._chispas.push({
        x: Math.cos(ang) * 0.9, y: Math.sin(ang) * 0.9 - 0.1,
        vx: Math.cos(ang) * vel, vy: Math.sin(ang) * vel - 0.6,
        vida: 1, dur: 0.8 + Math.random() * 0.7, tam: 0.025 + Math.random() * 0.035,
        col: this._pal.chispa[i % this._pal.chispa.length], rot: Math.random() * TAU,
        estrella: Math.random() < 0.55
      });
    }
  };

  Mascota.prototype._actualizarChispas = function (dt) {
    for (var i = this._chispas.length - 1; i >= 0; i--) {
      var c = this._chispas[i];
      c.x += c.vx * dt; c.y += c.vy * dt;
      c.vy += 1.4 * dt; c.vx *= 0.985;
      c.rot += dt * 4;
      c.vida -= dt / c.dur;
      if (c.vida <= 0) this._chispas.splice(i, 1);
    }
  };

  // ---------------------------------------------------------------- dibujo
  Mascota.prototype._dibujar = function (s, celebra, enCelebracion, red) {
    var ctx = this._ctx;
    if (!ctx) return;
    var pal = this._pal;
    var S = this.tamano, dpr = this._dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, S, S);

    var R = S * 0.27;
    var cx = S / 2, cy = S / 2 + S * 0.02;
    var ag = this._ag * this._habla;
    var mov = red ? 0.15 : 1;

    // Respiración + salto de celebración.
    var resp = Math.sin(s * TAU / 4.2) * 0.022 * mov;
    var salto = 0, squash = 0;
    if (enCelebracion && !red) {
      var b = celebra < 0.7 ? Math.sin((celebra / 0.7) * Math.PI) : 0.25 * Math.sin(((celebra - 0.7) / 0.3) * Math.PI);
      salto = -b * R * 0.45;
      squash = celebra < 0.08 ? -(celebra / 0.08) * 0.12 : celebra < 0.7 ? 0.06 * Math.sin((celebra / 0.7) * Math.PI) : 0;
    }
    cy += salto;
    var escala = 1 + resp + ag * 0.09 * mov + this._escucha * this._us * 0.03 * mov;
    var sx = escala * (1 - squash * 0.6), sy = escala * (1 + squash);
    var Rx = R * sx, Ry = R * sy;

    // Glow de fondo.
    var gI = 0.35 + ag * 0.35 + (enCelebracion ? 0.25 : 0);
    var glow = ctx.createRadialGradient(cx, cy, R * 0.4, cx, cy, R * 2.0);
    glow.addColorStop(0, "rgba(" + pal.glow + "," + (gI * 0.55).toFixed(3) + ")");
    glow.addColorStop(0.45, "rgba(" + pal.glow + "," + (gI * 0.18).toFixed(3) + ")");
    glow.addColorStop(1, "rgba(" + pal.glow + ",0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, S, S);

    // Ondas concéntricas.
    for (var i = 0; i < this._ondas.length; i++) {
      var o = this._ondas[i];
      ctx.beginPath();
      ctx.arc(cx, cy, R * o.r * escala, 0, TAU);
      ctx.strokeStyle = "rgba(" + o.c + "," + clamp(o.a, 0, 1).toFixed(3) + ")";
      ctx.lineWidth = o.w;
      ctx.stroke();
    }

    // Anillo de escucha (verde), reacciona a la voz del usuario.
    if (this._escucha > 0.02) {
      var ra = R * (1.2 + this._us * 0.18 * mov + Math.sin(s * 2.4) * 0.015 * mov) * escala;
      ctx.beginPath();
      ctx.arc(cx, cy, ra, 0, TAU);
      ctx.strokeStyle = "rgba(" + VERDE + "," + (this._escucha * (0.35 + this._us * 0.6)).toFixed(3) + ")";
      ctx.lineWidth = 2 + this._us * 3;
      ctx.stroke();
      // arco que gira, da sensación de "atento"
      ctx.beginPath();
      var a0 = s * 1.6 * mov;
      ctx.arc(cx, cy, ra + 5, a0, a0 + 0.9);
      ctx.strokeStyle = "rgba(" + VERDE + "," + (this._escucha * 0.55).toFixed(3) + ")";
      ctx.lineWidth = 2;
      ctx.lineCap = "round";
      ctx.stroke();
    }

    // Órbita de la entrevistadora: mitad trasera.
    if (this.variante === "entrevista") this._orbita(ctx, cx, cy, R * escala, s, mov, true);

    // Cuerpo: blob con borde orgánico.
    this._blob(ctx, cx, cy, Rx, Ry, s, ag, mov);
    var gr = ctx.createRadialGradient(cx - Rx * 0.35, cy - Ry * 0.45, R * 0.05, cx, cy, Math.max(Rx, Ry) * 1.15);
    gr.addColorStop(0, pal.centro);
    gr.addColorStop(0.35, pal.medio);
    gr.addColorStop(0.8, pal.borde);
    gr.addColorStop(1, pal.sombra);
    ctx.fillStyle = gr;
    ctx.fill();

    // Brillo interior (rim light) y reflejo especular.
    ctx.save();
    ctx.clip();
    var rim = ctx.createRadialGradient(cx + Rx * 0.25, cy + Ry * 0.55, R * 0.1, cx + Rx * 0.25, cy + Ry * 0.55, R * 0.9);
    rim.addColorStop(0, "rgba(255,255,255," + (0.18 + ag * 0.25).toFixed(3) + ")");
    rim.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = rim;
    ctx.fillRect(cx - R * 2, cy - R * 2, R * 4, R * 4);
    ctx.restore();
    ctx.beginPath();
    ctx.ellipse(cx - Rx * 0.38, cy - Ry * 0.52, R * 0.22, R * 0.11, -0.55, 0, TAU);
    ctx.fillStyle = "rgba(255,255,255,0.38)";
    ctx.fill();

    // Partículas de "pensando".
    if (this._piensa > 0.02) {
      for (var p = 0; p < 3; p++) {
        var ang = s * (red ? 0.6 : 2.2) + p * TAU / 3;
        var px = cx + Math.cos(ang) * R * 1.32, py = cy - R * 0.1 + Math.sin(ang) * R * 0.42;
        var tamP = R * (0.055 + 0.02 * Math.sin(s * 3 + p));
        ctx.beginPath();
        ctx.arc(px, py, tamP, 0, TAU);
        ctx.fillStyle = "rgba(255,255,255," + (this._piensa * (0.55 + 0.35 * Math.sin(ang))).toFixed(3) + ")";
        ctx.fill();
      }
    }

    this._ojos(ctx, cx, cy, R * escala, s, enCelebracion);

    if (this.variante === "entrevista") this._orbita(ctx, cx, cy, R * escala, s, mov, false);

    // Chispas.
    for (var c = 0; c < this._chispas.length; c++) {
      var ch = this._chispas[c];
      var x = cx + ch.x * R * 1.6, y = cy - salto + ch.y * R * 1.6, tm = ch.tam * S * clamp(ch.vida * 1.4, 0, 1);
      ctx.globalAlpha = clamp(ch.vida * 1.5, 0, 1);
      ctx.fillStyle = ch.col;
      if (ch.estrella) this._estrella(ctx, x, y, tm, ch.rot);
      else { ctx.beginPath(); ctx.arc(x, y, tm * 0.5, 0, TAU); ctx.fill(); }
    }
    ctx.globalAlpha = 1;
  };

  Mascota.prototype._blob = function (ctx, cx, cy, Rx, Ry, s, ag, mov) {
    var N = 72;
    var amp = (0.018 + ag * 0.11) * mov;
    var vel = 1 + ag * 5;
    var e = this.variante === "entrevista";
    ctx.beginPath();
    for (var i = 0; i <= N; i++) {
      var a = (i / N) * TAU;
      var d = Math.sin(a * 3 + s * 1.3 * vel) * 0.5
            + Math.sin(a * 5 - s * 1.9 * vel + 1.3) * 0.3
            + Math.sin(a * 2 + s * 0.7) * 0.35
            + Math.sin(a * 7 + s * 3.1 * vel) * 0.18 * ag * 2;
      var r = 1 + d * amp;
      // La entrevistadora tiene una silueta levemente más alta (gota) que Paso.
      var gota = e ? 1 + 0.05 * Math.max(0, -Math.sin(a)) : 1;
      var x = cx + Math.cos(a) * Rx * r, y = cy + Math.sin(a) * Ry * r * gota;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.closePath();
  };

  Mascota.prototype._orbita = function (ctx, cx, cy, R, s, mov, atras) {
    var inc = -0.32, rx = R * 1.42, ry = R * 0.36;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(inc);
    ctx.beginPath();
    // Trasera: mitad superior (0..PI invertido); delantera: mitad inferior.
    if (atras) ctx.ellipse(0, 0, rx, ry, 0, Math.PI, TAU);
    else ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI);
    ctx.strokeStyle = atras ? "rgba(255,210,255,0.28)" : "rgba(255,225,255,0.7)";
    ctx.lineWidth = atras ? 1.5 : 2;
    ctx.stroke();
    // Lunita que recorre la órbita.
    var ang = (s * 0.9 * (mov < 1 ? 0.2 : 1)) % TAU;
    var delante = Math.sin(ang) > 0;
    if (delante !== atras) {
      var mx = Math.cos(ang) * rx, my = Math.sin(ang) * ry;
      ctx.beginPath();
      ctx.arc(mx, my, R * 0.07, 0, TAU);
      ctx.fillStyle = atras ? "rgba(255,220,255,0.55)" : "#ffe6ff";
      ctx.fill();
    }
    ctx.restore();
  };

  Mascota.prototype._ojos = function (ctx, cx, cy, R, s, feliz) {
    var sep = R * 0.3, oy = cy - R * 0.08;
    var mx = this._mira.x, my = this._mira.y;
    // La cara entera se desplaza un poco hacia donde mira (efecto 3D).
    var fx = mx * R * 0.12, fy = my * R * 0.08;
    var rx = R * 0.13, ry = R * 0.18;
    var atento = this._escucha * 0.12;
    ry *= 1 + atento;
    var cierre = clamp(this._parpadeo, 0, 1);

    for (var lado = -1; lado <= 1; lado += 2) {
      var ex = cx + lado * sep + fx, ey = oy + fy;
      if (feliz) {
        // Ojos felices: arcos "^".
        ctx.beginPath();
        ctx.arc(ex, ey + ry * 0.35, rx * 1.05, Math.PI * 1.12, Math.PI * 1.88);
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = R * 0.075;
        ctx.lineCap = "round";
        ctx.stroke();
        continue;
      }
      var ryEf = Math.max(ry * (1 - cierre * 0.92), R * 0.012);
      ctx.beginPath();
      ctx.ellipse(ex, ey, rx, ryEf, 0, 0, TAU);
      ctx.fillStyle = "#ffffff";
      ctx.fill();
      if (cierre < 0.85) {
        ctx.save();
        ctx.clip();
        var pr = rx * 0.58;
        var px = ex + mx * (rx - pr) * 0.95, py = ey + my * (ry - pr) * 0.9;
        ctx.beginPath();
        ctx.arc(px, py, pr, 0, TAU);
        ctx.fillStyle = this._pal.pupila;
        ctx.fill();
        ctx.beginPath();
        ctx.arc(px - pr * 0.35, py - pr * 0.4, pr * 0.3, 0, TAU);
        ctx.fillStyle = "rgba(255,255,255,0.9)";
        ctx.fill();
        ctx.restore();
      }
    }
  };

  Mascota.prototype._estrella = function (ctx, x, y, r, rot) {
    ctx.beginPath();
    for (var i = 0; i < 8; i++) {
      var a = rot + i * Math.PI / 4, rr = i % 2 === 0 ? r : r * 0.32;
      var px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.fill();
  };

  global.Mascota = Mascota;
})(typeof window !== "undefined" ? window : this);
