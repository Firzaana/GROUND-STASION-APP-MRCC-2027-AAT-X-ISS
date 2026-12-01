// Model roket 3D (Three.js). Sumbu, sudut pandang, dan cara memutar sama dengan cansatv3.py.
// Bentuk: badan ramping hijau zaitun, hidung ogive lancip, pita merah-putih di bawah hidung,
// 4 sirip miring, nozzle. Z+ = hidung (atas).
// Digambar ulang hanya saat orientasi berubah, jadi ringan untuk baterai laptop.
import { useEffect, useRef } from "react";
import * as THREE from "three";

const R = 0.17; // jari-jari badan
const C = {
  body: "#8A8C6E",     // hijau zaitun
  nose: "#6E7158",     // ujung hidung lebih gelap
  collar: "#C9CAB8",   // cincin terang di bawah hidung
  bandTop: "#D7261E",  // pita merah (atas)
  bandLow: "#F4F4F0",  // pita putih (bawah)
  fin: "#8F9173",
  nozzle: "#4A4D42",
};
const AXIS = { x: "#B91C1C", y: "#15803D", z: "#1D4ED8" };

function material(color: string) {
  return new THREE.MeshLambertMaterial({ color, side: THREE.DoubleSide });
}

/** Benda putar dari profil [z, jari-jari], sumbu putar = Z (seperti add_revolve di Python). */
function revolve(profile: [number, number][], color: string) {
  const pts = profile.map(([z, r]) => new THREE.Vector2(r, z));
  const mesh = new THREE.Mesh(new THREE.LatheGeometry(pts, 32), material(color));
  mesh.rotation.x = Math.PI / 2; // sumbu Lathe (Y) -> Z
  return mesh;
}

function label(text: string, color: string, scale = 0.32) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext("2d")!;
  ctx.font = "bold 40px Segoe UI, Arial, sans-serif";
  ctx.fillStyle = color;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 128, 32);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), depthTest: false }));
  sprite.scale.set(scale * 4, scale, 1);
  return sprite;
}

function line(points: [number, number, number][], color: string, dashed = false) {
  const geo = new THREE.BufferGeometry().setFromPoints(points.map((p) => new THREE.Vector3(...p)));
  const mat = dashed
    ? new THREE.LineDashedMaterial({ color, dashSize: 0.06, gapSize: 0.06 })
    : new THREE.LineBasicMaterial({ color });
  const l = new THREE.Line(geo, mat);
  if (dashed) l.computeLineDistances();
  return l;
}

/** Logo Telkom University (buku merah terbuka di atas huruf U abu-abu), digambar di canvas
 *  supaya tidak butuh file gambar dan tetap tajam. Latar transparan untuk ditempel di badan roket. */
function drawLogo() {
  const cv = document.createElement("canvas");
  cv.width = 300;
  cv.height = 300;
  const x = cv.getContext("2d")!;
  const poly = (pts: [number, number][], color: string) => {
    x.beginPath();
    pts.forEach(([px, py], i) => (i ? x.lineTo(px, py) : x.moveTo(px, py)));
    x.closePath();
    x.fillStyle = color;
    x.fill();
  };
  // buku terbuka: halaman kiri lebih terang, kanan lebih gelap, lipatan di tengah
  poly([[72, 38], [150, 52], [150, 84], [72, 72]], "#ED1C24");
  poly([[150, 52], [228, 38], [228, 72], [150, 84]], "#BE1E2D");
  // huruf U: lengkung luar & dalam
  const U = new Path2D();
  U.moveTo(76, 122); U.lineTo(124, 122); U.lineTo(124, 205);
  U.arc(150, 205, 26, Math.PI, 0, true);
  U.lineTo(176, 122); U.lineTo(224, 122); U.lineTo(224, 205);
  U.arc(150, 205, 74, 0, Math.PI, false);
  U.closePath();
  x.fillStyle = "#A7A9AC";
  x.fill(U);
  // sisi kanan sedikit lebih gelap, bagian bawah tengah abu tua (seperti logo aslinya)
  x.save();
  x.clip(U);
  x.fillStyle = "#939598";
  x.fillRect(176, 110, 60, 200);
  x.fillStyle = "#58595B";
  x.fillRect(124, 205, 52, 80);
  x.restore();
  return cv;
}

function buildRocket() {
  const g = new THREE.Group();
  // nozzle di ekor
  g.add(revolve([[-1.36, 0.115], [-1.3, 0.13], [-1.2, 0.12], [-1.12, 0.1]], C.nozzle));
  // badan & pita (dari bawah ke atas): badan panjang, cincin, putih, merah, cincin, lalu hidung
  for (const [z0, z1, col] of [
    [-1.12, 0.62, C.body],
    [0.62, 0.7, C.collar],
    [0.7, 0.84, C.bandLow],
    [0.84, 0.98, C.bandTop],
    [0.98, 1.06, C.collar],
  ] as [number, number, string][]) {
    g.add(revolve([[z0, R], [z1, R]], col));
  }
  // garis tipis di antara pita, seperti sambungan di gambar acuan
  for (const z of [0.62, 0.7, 0.84, 0.98, 1.06]) {
    const ringPts: [number, number, number][] = [];
    for (let i = 0; i <= 48; i++) {
      const t = (i / 48) * Math.PI * 2;
      ringPts.push([(R + 0.002) * Math.cos(t), (R + 0.002) * Math.sin(t), z]);
    }
    g.add(line(ringPts, "#7A7B68"));
  }
  // logo di badan (depan & belakang), ditempel sebagai potongan silinder tipis di luar badan
  const logoTex = new THREE.CanvasTexture(drawLogo());
  logoTex.colorSpace = THREE.SRGBColorSpace;
  logoTex.anisotropy = 4;
  const logoMat = new THREE.MeshLambertMaterial({ map: logoTex, transparent: true, alphaTest: 0.05, side: THREE.FrontSide });
  for (const facing of [-58, 122]) { // -58° = arah kamera awal (azim di Python)
    const center = THREE.MathUtils.degToRad(facing + 90);
    const span = 2.2; // radian, ±0,37 satuan lebar di badan
    const decal = new THREE.Mesh(new THREE.CylinderGeometry(R + 0.003, R + 0.003, 0.44, 32, 1, true, center - span / 2, span), logoMat);
    decal.rotation.x = Math.PI / 2;
    decal.position.z = 0.22;
    g.add(decal);
  }

  // hidung ogive: bagian bawah terang, ujung gelap, meruncing tajam
  const ogive = (s: number) => R * Math.pow(Math.max(0, 1 - s), 0.62) * Math.sqrt(Math.max(0, 1 - 0.15 * s));
  const lowNose: [number, number][] = [], tip: [number, number][] = [];
  const L = 0.72, split = 3 / 12; // titik batas dipakai kedua bagian supaya tidak ada celah
  for (let i = 0; i <= 12; i++) {
    const s = i / 12;
    const pt: [number, number] = [1.06 + L * s, ogive(s)];
    if (s <= split + 1e-9) lowNose.push(pt);
    if (s >= split - 1e-9) tip.push(pt);
  }
  g.add(revolve(lowNose, C.collar));
  g.add(revolve(tip, C.nose));

  // 4 sirip miring di bawah (tepi depan menyapu ke belakang, ujung menjulur melewati ekor)
  const shape = new THREE.Shape();
  shape.moveTo(R - 0.01, -0.6);
  shape.lineTo(R + 0.38, -1.06);
  shape.lineTo(R + 0.38, -1.46);
  shape.lineTo(R - 0.01, -1.12);
  shape.closePath();
  const finGeo = new THREE.ExtrudeGeometry(shape, { depth: 0.02, bevelEnabled: false });
  finGeo.translate(0, 0, -0.01);
  for (const deg of [45, 135, 225, 315]) {
    const pivot = new THREE.Group();
    const fin = new THREE.Mesh(finGeo, material(C.fin));
    fin.rotation.x = Math.PI / 2; // bidang sirip memuat sumbu roket
    pivot.add(fin);
    pivot.rotation.z = THREE.MathUtils.degToRad(deg);
    g.add(pivot);
  }

  // sumbu badan CanSat (ikut berputar)
  g.add(line([[0, 0, 0], [1.05, 0, 0]], AXIS.x));
  g.add(line([[0, 0, 0], [0, 1.05, 0]], AXIS.y));
  g.add(line([[0, 0, 0], [0, 0, 2.05]], AXIS.z));
  const lx = label("X", AXIS.x); lx.position.set(1.25, 0, 0); g.add(lx);
  const ly = label("Y", AXIS.y); ly.position.set(0, 1.25, 0); g.add(ly);
  const ln = label("NOSE +Z", AXIS.z); ln.position.set(0, 0, 2.2); g.add(ln);
  const lt = label("TAIL", AXIS.x); lt.position.set(0, 0, -1.62); g.add(lt);
  return g;
}

function buildReference() {
  // cincin + silang di dasar dan garis putus-putus "UP" (sama dengan versi Python)
  const g = new THREE.Group();
  const ring: [number, number, number][] = [];
  for (let i = 0; i <= 120; i++) {
    const t = (i / 120) * Math.PI * 2;
    ring.push([1.3 * Math.cos(t), 1.3 * Math.sin(t), -1.7]);
  }
  g.add(line(ring, "#AEB8C6"));
  g.add(line([[-1.3, 0, -1.7], [1.3, 0, -1.7]], "#AEB8C6"));
  g.add(line([[0, -1.3, -1.7], [0, 1.3, -1.7]], "#AEB8C6"));
  g.add(line([[1.3, 0, -1.7], [1.3, 0, 1.7]], "#4B5563", true));
  const up = label("UP", "#4B5563", 0.26); up.position.set(1.3, 0, 1.85); g.add(up);
  return g;
}

// smooth = false di mode latihan 20 ms: data sudah rapat, roket langsung mengikuti paket
type Props = { roll: number; pitch: number; yaw: number; height?: number; smooth?: boolean };

export function Rocket3D({ roll, pitch, yaw, height = 420, smooth = true }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const state = useRef<{ renderer: THREE.WebGLRenderer; scene: THREE.Scene; camera: THREE.PerspectiveCamera; rocket: THREE.Group } | null>(null);

  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      el.textContent = "Browser ini tidak mendukung WebGL, model 3D tidak bisa ditampilkan.";
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.add(new THREE.AmbientLight(0xffffff, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.9);
    sun.position.set(0.35, -0.55, 0.75); // arah cahaya sama dengan LIGHT di Python
    scene.add(sun);
    scene.add(buildReference());
    const rocket = buildRocket();
    scene.add(rocket);

    // sudut pandang Python: view_init(elev=20, azim=-58)
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
    camera.up.set(0, 0, 1);
    const elev = THREE.MathUtils.degToRad(20), azim = THREE.MathUtils.degToRad(-58), d = 6.2;
    camera.position.set(d * Math.cos(elev) * Math.cos(azim), d * Math.cos(elev) * Math.sin(azim), d * Math.sin(elev));
    camera.lookAt(0, 0, 0);

    state.current = { renderer, scene, camera, rocket };
    const resize = () => {
      const w = Math.max(200, el.clientWidth);
      renderer.setSize(w, height);
      camera.aspect = w / height;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    return () => {
      ro.disconnect();
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        const mat = m.material as THREE.Material | THREE.Material[] | undefined;
        (Array.isArray(mat) ? mat : mat ? [mat] : []).forEach((x) => x.dispose());
      });
      renderer.dispose();
      el.innerHTML = "";
      state.current = null;
    };
  }, [height]);

  // Paket datang 1 Hz. Supaya roket tidak melompat sekali per detik, orientasi tampilan
  // bergerak halus (slerp) menuju orientasi paket terbaru; nilai akhirnya tetap persis data paket.
  const target = useRef<THREE.Quaternion | null>(null);
  const raf = useRef(0);

  useEffect(() => () => cancelAnimationFrame(raf.current), []);

  useEffect(() => {
    const s = state.current;
    if (!s) return;
    // sama dengan get_rotation() di Python: R = Rz(yaw) · Ry(pitch) · Rx(roll)
    const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(
      THREE.MathUtils.degToRad(roll), THREE.MathUtils.degToRad(pitch), THREE.MathUtils.degToRad(yaw), "ZYX"));
    const first = target.current === null;
    target.current = q;
    if (first || !smooth || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
      s.rocket.quaternion.copy(q);
      s.renderer.render(s.scene, s.camera);
      return;
    }
    if (raf.current) return; // animasi sedang berjalan, cukup ganti tujuannya
    let last = performance.now();
    const step = (t: number) => {
      const st = state.current, goal = target.current;
      if (!st || !goal) { raf.current = 0; return; }
      const dt = Math.min(0.1, (t - last) / 1000);
      last = t;
      st.rocket.quaternion.slerp(goal, 1 - Math.exp(-dt / 0.2)); // ±95% dalam 0,6 s
      if (st.rocket.quaternion.angleTo(goal) < 0.002) st.rocket.quaternion.copy(goal);
      st.renderer.render(st.scene, st.camera);
      raf.current = st.rocket.quaternion.equals(goal) ? 0 : requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
  }, [roll, pitch, yaw, smooth]);

  return <div ref={host} className="rocket3d" style={{ height }} role="img"
    aria-label={`Model 3D CanSat: roll ${roll.toFixed(1)}°, pitch ${pitch.toFixed(1)}°, yaw ${yaw.toFixed(1)}°`} />;
}
