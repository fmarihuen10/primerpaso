/* Mascota3D · "Paso Sereno": esfera mate con ojos grandes y una sola sonrisa (Three.js).
   Mismo API que Mascota: estado(e), agente, usuario, simulado, destruir().
   Si WebGL o la carga de Three fallan, delega en el respaldo recibido. */
(function () {
  const PALETAS = {
    paso:       { cuerpo: 0x2f63e0, brillo: 0x5b8cff },
    entrevista: { cuerpo: 0x0f9a72, brillo: 0x3fbf8a },
  };
  const TINTA = 0x0f172a, ESCUCHA = 0x3fd39a, PIENSA = 0xf6c343;

  let threePromesa = null;
  const cargarThree = () => (threePromesa ||= import("https://esm.sh/three@0.170.0"));

  function webglDisponible() {
    try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); }
    catch { return false; }
  }

  class Mascota3D {
    constructor(contenedor, { variante = "paso", tamano = 220, respaldo } = {}) {
      this.contenedor = contenedor; this.variante = variante; this.tamano = tamano;
      this.respaldo = respaldo; this.delegado = null;
      this._agente = 0; this._usuario = 0; this._simulado = false;
      this._estado = "inactivo"; this.vivo = true; this.saltoT = -10;
      this.mq = matchMedia("(prefers-reduced-motion: reduce)");

      contenedor.innerHTML = "";
      this.el = document.createElement("div");
      this.el.className = `mascota-3d sereno ${variante}`;
      this.el.setAttribute("aria-hidden", "true");
      this.el.style.width = this.el.style.height = tamano + "px";
      contenedor.appendChild(this.el);

      if (!webglDisponible()) { this._fallar(new Error("WebGL no disponible")); return; }
      cargarThree().then((THREE) => this.vivo && this._montar(THREE)).catch((e) => this._fallar(e));
    }

    _fallar(err) {
      console.warn("Mascota3D: uso respaldo", err);
      if (!this.vivo) return;
      this.el.remove();
      if (this.respaldo) {
        this.delegado = this.respaldo();
        this.delegado.agente = this._agente; this.delegado.usuario = this._usuario; this.delegado.simulado = this._simulado;
        this.delegado.estado(this._estado);
      }
    }

    get agente() { return this._agente; }
    set agente(v) { this._agente = v; if (this.delegado) this.delegado.agente = v; }
    get usuario() { return this._usuario; }
    set usuario(v) { this._usuario = v; if (this.delegado) this.delegado.usuario = v; }
    get simulado() { return this._simulado; }
    set simulado(v) { this._simulado = v; if (this.delegado) this.delegado.simulado = v; }

    estado(e) {
      if (this.delegado) return this.delegado.estado(e);
      if (e === "celebrando") { this.saltoT = this.t ?? 0; this.celebraHasta = (this.t ?? 0) + 1.6; return; }
      this._estado = e; this.el.dataset.estado = e;
    }

    destruir() {
      this.vivo = false;
      if (this.delegado) this.delegado.destruir?.();
      cancelAnimationFrame(this.raf);
      this.renderer?.dispose();
      this.el.remove();
    }

    _montar(THREE) {
      const pal = PALETAS[this.variante] || PALETAS.paso;
      const lerp = THREE.MathUtils.lerp;
      let renderer;
      try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" }); }
      catch (e) { this._fallar(e); return; }
      this.renderer = renderer;
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
      renderer.setSize(this.tamano, this.tamano);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      this.el.appendChild(renderer.domElement);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
      camera.position.set(0, 0.2, 7.4);
      camera.lookAt(0, 0.05, 0);

      scene.add(new THREE.HemisphereLight(0xffffff, 0x1e293b, 1.6));
      const key = new THREE.DirectionalLight(0xffffff, 2.4); key.position.set(3, 4, 5); scene.add(key);
      const rim = new THREE.DirectionalLight(pal.brillo, 1.6); rim.position.set(-4, 2, -3); scene.add(rim);

      const mat = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.62, metalness: 0, ...o });
      const ESF = new THREE.SphereGeometry(1, 48, 32);
      const tinta = mat(TINTA, { roughness: 0.3 });

      const pivot = new THREE.Group(); scene.add(pivot);
      const cuerpo = new THREE.Group(); const arriba = new THREE.Group();
      pivot.add(cuerpo, arriba);

      const R = 1.2;
      const bola = new THREE.Mesh(ESF, mat(pal.cuerpo, { roughness: 0.7 }));
      bola.scale.setScalar(R); cuerpo.add(bola);

      const mira = new THREE.Group(); cuerpo.add(mira);
      const ojos = [-1, 1].map((s) => {
        const o = new THREE.Mesh(ESF, tinta);
        o.scale.set(0.13, 0.17, 0.065); o.position.set(s * 0.4, 0.18, 1.08);
        mira.add(o); return o;
      });
      const brillos = ojos.map((o) => {
        const b = new THREE.Mesh(ESF, new THREE.MeshBasicMaterial({ color: 0xffffff }));
        b.scale.setScalar(0.035); b.position.set(o.position.x + 0.04, o.position.y + 0.06, 1.15);
        mira.add(b); return b;
      });

      const mR = 0.22;
      const sonrisa = new THREE.Mesh(new THREE.TorusGeometry(mR, mR * 0.22, 12, 32, Math.PI), tinta);
      sonrisa.rotation.set(-0.25, 0, Math.PI); sonrisa.position.set(0, -0.22, 1.14); cuerpo.add(sonrisa);

      const habla = new THREE.Mesh(ESF, tinta);
      habla.position.set(0, -0.32, 1.14); cuerpo.add(habla);

      const abierta = new THREE.Mesh(
        new THREE.SphereGeometry(mR * 1.15, 32, 16, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2),
        mat(TINTA, { roughness: 0.3, side: THREE.DoubleSide })
      );
      abierta.scale.z = 0.35; abierta.position.set(0, -0.19, 1.14); cuerpo.add(abierta);

      const anilloMat = new THREE.MeshBasicMaterial({ color: ESCUCHA, transparent: true, opacity: 0.6, depthWrite: false });
      const anillo = new THREE.Mesh(new THREE.TorusGeometry(1.55, 0.035, 12, 96), anilloMat);
      arriba.add(anillo);

      const puntos = new THREE.Group(); arriba.add(puntos);
      const mPiensa = mat(PIENSA, { roughness: 0.45 });
      const gotas = [[0.95, 1.45], [1.25, 1.58], [1.55, 1.7]].map(([x, y]) => {
        const d = new THREE.Mesh(ESF, mPiensa); d.position.set(x, y, 0); puntos.add(d); return d;
      });

      const mostrar = (o, on, k) => { const v = lerp(o.userData.v ?? 0, on ? 1 : 0, k); o.userData.v = v; o.visible = v > 0.01; return v; };

      const arr = { on: false, x: 0, rot: 0 };
      const cv = renderer.domElement;
      cv.style.touchAction = "pan-y"; cv.style.cursor = "grab";
      cv.addEventListener("pointerdown", (e) => { arr.on = true; arr.x = e.clientX; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => { if (arr.on) { arr.rot += (e.clientX - arr.x) * 0.012; arr.x = e.clientX; } });
      const fin = () => (arr.on = false);
      cv.addEventListener("pointerup", fin); cv.addEventListener("pointercancel", fin);

      const reloj = new THREE.Clock();
      this.t = 0;
      const ciclo = () => {
        if (!this.vivo) return;
        const dt = Math.min(reloj.getDelta(), 0.05);
        const quieto = this.mq.matches || document.body.classList.contains("quieto");
        if (!quieto) this.t += dt;
        const t = this.t, k = quieto ? 1 : 1 - Math.exp(-dt * 7);
        const celebra = t < (this.celebraHasta ?? -1);
        let st = celebra ? "celebrando" : this._estado;
        const nivel = this._simulado ? Math.max(0, 0.35 + 0.35 * Math.sin(t * 9) * Math.sin(t * 4.3)) : this._agente;
        if (st !== "celebrando" && nivel > 0.06 && st !== "pensando") st = "hablando";

        cuerpo.scale.setScalar(quieto ? 1 : 1 + 0.02 * Math.sin(t * 1.4) + (st === "hablando" ? nivel * 0.05 : 0));
        const jt = t - this.saltoT;
        const salto = !quieto && jt < 0.9 ? Math.sin((jt / 0.9) * Math.PI) * 0.35 : 0;
        cuerpo.position.y = arriba.position.y = salto;
        cuerpo.rotation.z = lerp(cuerpo.rotation.z, st === "escuchando" ? -0.12 : 0, k);

        if (!arr.on) arr.rot = lerp(arr.rot, 0, quieto ? 1 : 1 - Math.exp(-dt * 3));
        pivot.rotation.y = arr.rot + (quieto ? 0 : Math.sin(t * 0.5) * 0.25);

        const parpadeo = !quieto && t % 5.2 > 5.05 ? 0.12 : 1;
        ojos.forEach((o) => (o.scale.y = 0.17 * parpadeo));
        brillos.forEach((b) => (b.visible = parpadeo > 0.5));
        const arribaMira = st === "pensando";
        mira.position.x = lerp(mira.position.x, arribaMira ? 0.06 : 0, k);
        mira.position.y = lerp(mira.position.y, arribaMira ? 0.1 : 0, k);

        sonrisa.scale.setScalar(Math.max(0.0001, mostrar(sonrisa, st === "inactivo" || st === "escuchando" || st === "pensando", k)));
        const vh = mostrar(habla, st === "hablando", k);
        const ab = quieto ? 0.5 : 0.25 + Math.min(1, nivel * 1.6) * 0.45;
        habla.scale.set(mR * 0.65 * vh + 0.0001, mR * ab * vh + 0.0001, mR * 0.3 * vh + 0.0001);
        abierta.scale.setScalar(Math.max(0.0001, mostrar(abierta, st === "celebrando", k))); abierta.scale.z *= 0.35;

        const va = mostrar(anillo, st === "escuchando", k);
        const fase = quieto ? 0.3 : (t % 2.6) / 2.6;
        const u = Math.min(1, this._usuario * 1.6);
        anillo.scale.setScalar(Math.max(0.0001, va * (0.94 + 0.18 * fase + u * 0.12)));
        anilloMat.opacity = 0.75 * (1 - fase) * va + u * 0.25 * va;

        const vp = mostrar(puntos, st === "pensando", k);
        gotas.forEach((d, i) => d.scale.setScalar(Math.max(0.0001, vp * 0.1 * (quieto ? 1 : 0.65 + 0.35 * (0.5 + 0.5 * Math.sin(t * 3.4 - i * 0.9))))));

        renderer.render(scene, camera);
        this.raf = requestAnimationFrame(ciclo);
      };
      ciclo();
    }
  }

  window.Mascota3D = Mascota3D;
})();
