// PsetCheck 3D viewer: reads the checked IFC in the browser with web-ifc (WebAssembly) and draws it with three.js.
// Python only hands over two files: the checked IFC and a small JSON with the result of every element.
import * as THREE from 'three';
import { OrbitControls } from './lib/OrbitControls.js';
import { computeBoundsTree, acceleratedRaycast } from './lib/three-mesh-bvh.js';
import { IfcAPI } from './lib/web-ifc-api.js';

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const params = new URLSearchParams(location.search);
const MODEL_URL = params.get('model') || '/viewer-data/model.ifc';
const RESULTS_URL = params.get('results') || '/viewer-data/results.json';
const COLOURS = { FAIL: 0xD9412F, PASS: 0x2FA35B, NONE: 0x6E6E74 };   // same red/green as the checked IFC
const t = { start: performance.now() };
const $ = (id) => document.getElementById(id);
const repaint = () => new Promise((r) => setTimeout(r, 0));   // let the browser draw the loading text
const fmt = (n) => n.toLocaleString('de-CH');

function setLoading(text, fraction) {
  $('loadtext').textContent = text;
  $('progress').firstElementChild.style.width = `${Math.round(fraction * 100)}%`;
}

// A typed array that grows: geometry of thousands of elements is appended piece by piece.
class Grow {
  constructor(Type, size = 1 << 20) { this.Type = Type; this.a = new Type(size); this.n = 0; }
  reserve(extra) {
    if (this.n + extra <= this.a.length) return;
    let size = this.a.length * 2;
    while (size < this.n + extra) size *= 2;
    const b = new this.Type(size); b.set(this.a.subarray(0, this.n)); this.a = b;
  }
  view() { return this.a.subarray(0, this.n); }
}

// One bucket per status. Everything of one colour becomes ONE mesh: few draw calls = fast.
// Every vertex also stores the element's expressID (= the STEP id #123 in the IFC), so a click knows the element.
// No normals: the material uses flat shading (computed on the GPU), which saves a third of the data.
function makeBucket() {
  return { pos: new Grow(Float32Array), ids: new Grow(Uint32Array), idx: new Grow(Uint32Array), vcount: 0 };
}

// Bounding box + sphere in one plain loop (three.js' generic version is ~10x slower on millions of vertices)
function setBounds(geometry, pos) {
  let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0; i < pos.length; i += 3) {
    const x = pos[i], y = pos[i + 1], z = pos[i + 2];
    if (x < x0) x0 = x; if (x > x1) x1 = x;
    if (y < y0) y0 = y; if (y > y1) y1 = y;
    if (z < z0) z0 = z; if (z > z1) z1 = z;
  }
  geometry.boundingBox = new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1));
  geometry.boundingSphere = geometry.boundingBox.getBoundingSphere(new THREE.Sphere());
}

// Software rendering (no graphics card, e.g. a VM): edge smoothing costs seconds there, on a real GPU almost nothing
function isSoftwareGL() {
  const gl = document.createElement('canvas').getContext('webgl2');
  if (!gl) return true;
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const name = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '';
  gl.getExtension('WEBGL_lose_context')?.loseContext();
  return /swiftshader|llvmpipe|software/i.test(name);
}

function statusKey(result) {
  if (!result) return 'NONE';
  return result.s.startsWith('FAIL') ? 'FAIL' : 'PASS';
}

async function main() {
  // 1. Start web-ifc and download both files at the same time
  setLoading('Starting viewer …', 0.05);
  const ifc = new IfcAPI();
  ifc.SetWasmPath(new URL('./lib/', import.meta.url).href, true);
  const [, modelBuffer, results] = await Promise.all([
    ifc.Init(),
    fetch(MODEL_URL).then((r) => { if (!r.ok) throw new Error('No checked model yet'); return r.arrayBuffer(); }),
    fetch(RESULTS_URL).then((r) => r.ok ? r.json() : {}),
  ]);
  t.fetched = performance.now();

  // 2. Parse the IFC (WebAssembly)
  setLoading(`Reading IFC (${(modelBuffer.byteLength / 1e6).toFixed(1)} MB) …`, 0.2);
  await repaint();
  const modelID = ifc.OpenModel(new Uint8Array(modelBuffer), { COORDINATE_TO_ORIGIN: true, CIRCLE_SEGMENTS: 12 });
  t.parsed = performance.now();

  // 3. Geometry: web-ifc delivers ready triangles per element; we only place them and sort them by colour
  setLoading('Preparing geometry …', 0.45);
  await repaint();
  const buckets = { FAIL: makeBucket(), PASS: makeBucket(), NONE: makeBucket() };
  const counts = { FAIL: 0, PASS: 0, NONE: 0 };
  const m = new THREE.Matrix4();
  let elements = 0;

  ifc.StreamAllMeshes(modelID, (flatMesh) => {
    const id = flatMesh.expressID;
    const key = statusKey(results[id]);
    const b = buckets[key];
    counts[key]++; elements++;
    const placed = flatMesh.geometries;
    for (let g = 0; g < placed.size(); g++) {
      const pg = placed.get(g);
      const geom = ifc.GetGeometry(modelID, pg.geometryExpressID);
      const verts = ifc.GetVertexArray(geom.GetVertexData(), geom.GetVertexDataSize());   // x y z nx ny nz …
      const index = ifc.GetIndexArray(geom.GetIndexData(), geom.GetIndexDataSize());
      m.fromArray(pg.flatTransformation);
      const e = m.elements;   // column-major: e[0] e[4] e[8] e[12] is the first row
      const vc = verts.length / 6;
      b.pos.reserve(vc * 3); b.ids.reserve(vc); b.idx.reserve(index.length);
      const P = b.pos.a, I = b.ids.a;
      let o = b.pos.n;
      // matrix x vertex written out by hand: much faster than a THREE.Vector3 per vertex (millions of them)
      for (let i = 0; i < vc; i++, o += 3) {
        const s = i * 6, x = verts[s], y = verts[s + 1], z = verts[s + 2];   // s+3..s+5 = normal, not needed
        P[o] = e[0] * x + e[4] * y + e[8] * z + e[12];
        P[o + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
        P[o + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
      }
      I.fill(id, b.ids.n, b.ids.n + vc);
      b.pos.n = o; b.ids.n += vc;
      const X = b.idx.a, base = b.vcount;
      for (let i = 0; i < index.length; i++) X[b.idx.n++] = index[i] + base;
      b.vcount += vc;
      geom.delete();
    }
  });
  ifc.CloseModel(modelID);
  t.geometry = performance.now();

  // 4. three.js scene: one mesh per colour, IFC is Z-up so the model is turned to three.js' Y-up
  setLoading('Drawing …', 0.85);
  await repaint();
  const renderer = new THREE.WebGLRenderer({ antialias: !isSoftwareGL() });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight);
  renderer.setClearColor(0x0B0B0C);
  $('scene').appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a80, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(1, 2, 1.5); scene.add(sun);
  const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 1e6);
  // Navigation like Rhino's perspective viewport: right drag rotates, Shift + right drag pans,
  // Ctrl + right drag zooms, the wheel zooms towards the cursor; left drag pans, a left click selects an element.
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: -1, RIGHT: THREE.MOUSE.ROTATE };   // left drag pans, a left click (no drag) still selects
  controls.zoomToCursor = true;
  controls.screenSpacePanning = true;
  controls.rotateSpeed = 0.9;
  // OrbitControls turns Shift + rotate into pan by itself; Ctrl must become zoom, so swap the button before it sees the event
  // plain right drag = our own orbit around the point under the cursor (below); Shift = pan, Ctrl = zoom stay with OrbitControls
  renderer.domElement.addEventListener('pointerdown', (e) => {
    controls.mouseButtons.RIGHT = e.shiftKey ? THREE.MOUSE.ROTATE /* OrbitControls: Shift + rotate = pan */
      : (e.ctrlKey || e.metaKey) ? THREE.MOUSE.DOLLY : -1;
  }, { capture: true });
  renderer.domElement.addEventListener('contextmenu', (e) => e.preventDefault());
  // Draw only when something changed (camera moved, click, toggle) instead of 60 times a second: saves CPU/GPU
  const render = () => renderer.render(scene, camera);
  controls.addEventListener('change', render);

  const model = new THREE.Group(); model.rotation.x = -Math.PI / 2; scene.add(model);
  const meshes = {}, materials = {};
  let triangles = 0;
  for (const [key, b] of Object.entries(buckets)) {
    if (!b.idx.n) continue;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(b.pos.view(), 3));

    geometry.setIndex(new THREE.BufferAttribute(b.idx.view(), 1));
    setBounds(geometry, b.pos.view());
    // colour per vertex, so the view can be recoloured by a single rule without rebuilding the meshes
    const col = new Uint8Array(b.ids.n * 3), c = new THREE.Color(COLOURS[key]);
    for (let i = 0; i < col.length; i += 3) { col[i] = c.r * 255; col[i + 1] = c.g * 255; col[i + 2] = c.b * 255; }
    geometry.setAttribute('color', new THREE.BufferAttribute(col, 3, true));
    geometry.userData.fullIndex = b.idx.view().slice();   // all triangles; filters pick from this copy
    materials[key] = new THREE.MeshLambertMaterial({ color: 0xffffff, vertexColors: true, side: THREE.DoubleSide, flatShading: true });
    meshes[key] = new THREE.Mesh(geometry, materials[key]);
    meshes[key].userData.ids = b.ids.view();   // expressID per vertex, kept on the CPU only (the GPU never needs it)
    model.add(meshes[key]);
    triangles += b.idx.n / 3;
  }

  function fit() {
    // camera distance so the whole bounding sphere fits into the view
    const box = new THREE.Box3();
    const v = new THREE.Vector3();
    for (const mesh of Object.values(meshes)) {
      if (!mesh.visible) continue;
      const pos = mesh.geometry.attributes.position.array, idx = mesh.geometry.index.array;
      if (idx.length === mesh.geometry.userData.fullIndex?.length) { box.expandByObject(mesh); continue; }
      const b = new THREE.Box3();
      for (let i = 0; i < idx.length; i++) { const o = idx[i] * 3; b.expandByPoint(v.set(pos[o], pos[o + 1], pos[o + 2])); }
      box.union(b.applyMatrix4(mesh.matrixWorld));
    }
    if (box.isEmpty()) box.setFromObject(model);
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const r = sphere.radius || 10;
    const dist = r / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.05;
    controls.target.copy(sphere.center);
    camera.position.copy(sphere.center).add(new THREE.Vector3(0.45, 0.6, 0.65).normalize().multiplyScalar(dist));
    camera.near = dist / 1000; camera.far = dist * 10; camera.updateProjectionMatrix(); controls.update();
  }
  fit();

  render();
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));   // wait until the picture is really on screen
  t.shown = performance.now();
  $('loading').style.display = 'none';

  window.__psetcheck = {
    elements, triangles: Math.round(triangles), counts,
    fetch: t.fetched - t.start, parse: t.parsed - t.fetched, geometry: t.geometry - t.parsed, display: t.shown - t.geometry, total: t.shown - t.start,
  };
  console.log('PSETCHECK_TIMINGS ' + JSON.stringify(window.__psetcheck));

  // 5. Picking: build the search trees after the model is visible, so they don't delay the first picture
  setTimeout(() => { for (const mesh of Object.values(meshes)) mesh.geometry.computeBoundsTree(); window.__psetcheck.bvh = true; }, 50);

  const raycaster = new THREE.Raycaster(); raycaster.firstHitOnly = true;
  const pointer = new THREE.Vector2();
  const highlightMat = new THREE.MeshBasicMaterial({ color: 0xFF8AD8, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  let highlight = null, down = null;

  const activeRule = () => ($('rule') ? $('rule').value : '');
  function showElement(id) {
    if (highlight) { model.remove(highlight); highlight.geometry.dispose(); highlight = null; }
    if (id == null) { $('panel').style.display = 'none'; render(); return; }
    // collect the clicked element's triangles for the pink highlight
    const pts = [];
    for (const mesh of Object.values(meshes)) {
      const g = mesh.geometry, ids = mesh.userData.ids, pos = g.attributes.position.array, idx = g.index.array;
      for (let i = 0; i < idx.length; i += 3) {
        if (ids[idx[i]] !== id) continue;
        for (let k = 0; k < 3; k++) { const o = idx[i + k] * 3; pts.push(pos[o], pos[o + 1], pos[o + 2]); }
      }
    }
    const hg = new THREE.BufferGeometry(); hg.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    highlight = new THREE.Mesh(hg, highlightMat); model.add(highlight);
    render();

    const r = results[id];
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    if (!r) {
      $('info').innerHTML = `<h2>Element #${id}</h2><div class="meta">not checked</div>`;
    } else {
      const ok = r.s === 'PASS';
      const rules = Object.entries(r.r).map(([rule, res]) =>
        `<div class="rule${rule === activeRule() ? ' sel' : ''}"><span>${esc(rule)}</span><span class="${res === 'PASS' ? 'ok' : 'bad'}">${esc(res)}</span></div>`).join('');
      $('info').innerHTML = `<h2>${esc(r.n || 'no name')}</h2><div class="meta">${esc(r.c)} · ${esc(r.g)}</div>
        <div class="status" style="background:${ok ? 'var(--pass)' : 'var(--fail)'}">${esc(r.s)}</div>${rules}`;
    }
    $('panel').style.display = 'block';
  }

  renderer.domElement.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;   // it was a drag, not a click
    pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const targets = Object.values(meshes).filter((mesh) => mesh.visible);
    const hit = raycaster.intersectObjects(targets, false)[0];
    window.__psetcheck.lastHit = hit ? hit.object.userData.ids[hit.face.a] : null;
    showElement(hit ? hit.object.userData.ids[hit.face.a] : null);
  });
  $('close').onclick = () => showElement(null);
  $('fit').onclick = fit;

  // Filter: status (all / only pass / only fail) and optionally one rule.
  // With a rule chosen, colours and filter follow that rule's result; elements the rule does not apply to are grey.
  const rules = [...new Set(Object.values(results).flatMap((r) => Object.keys(r.r || {})))]
    .sort((a, b) => a.localeCompare(b, 'de', { numeric: true }));
  const sel = $('rule');
  for (const r of rules) { const o = document.createElement('option'); o.value = r; o.textContent = r; sel.appendChild(o); }
  let shown = 'all', rule = '';
  const RGB = Object.fromEntries(Object.entries(COLOURS).map(([k, v]) => { const c = new THREE.Color(v); return [k, [c.r * 255, c.g * 255, c.b * 255]]; }));
  const keyCache = new Map();
  const keyOf = (id) => {
    let k = keyCache.get(id);
    if (k === undefined) {
      const r = results[id];
      if (!rule) k = statusKey(r);
      else { const v = r && r.r ? r.r[rule] : undefined; k = v === undefined ? 'NONE' : v === 'PASS' ? 'PASS' : 'FAIL'; }
      keyCache.set(id, k);
    }
    return k;
  };
  let bvhTimer = null;
  function applyFilter() {
    keyCache.clear();
    for (const mesh of Object.values(meshes)) {
      const g = mesh.geometry, ids = mesh.userData.ids, full = g.userData.fullIndex, col = g.attributes.color.array;
      for (let v = 0; v < ids.length; v++) { const c = RGB[keyOf(ids[v])]; col[v * 3] = c[0]; col[v * 3 + 1] = c[1]; col[v * 3 + 2] = c[2]; }
      g.attributes.color.needsUpdate = true;
      let idx;
      if (shown === 'all') idx = full.slice();
      else {
        idx = new Uint32Array(full.length); let n = 0;
        for (let i = 0; i < full.length; i += 3) {
          if (keyOf(ids[full[i]]) !== shown) continue;
          idx[n++] = full[i]; idx[n++] = full[i + 1]; idx[n++] = full[i + 2];
        }
        idx = idx.slice(0, n);
      }
      g.disposeBoundsTree?.();
      g.setIndex(new THREE.BufferAttribute(idx, 1));
      mesh.visible = idx.length > 0;
    }
    // close the panel if the selected element is now hidden
    if (highlight && shown !== 'all' && keyOf(window.__psetcheck.lastHit) !== shown) showElement(null);
    else if (highlight) showElement(window.__psetcheck.lastHit);
    render();
    clearTimeout(bvhTimer);   // picking trees are rebuilt after the picture is updated
    bvhTimer = setTimeout(() => { for (const mesh of Object.values(meshes)) if (mesh.visible) mesh.geometry.computeBoundsTree(); }, 60);
  }
  document.querySelectorAll('[data-show]').forEach((btn) => btn.onclick = () => {
    shown = btn.dataset.show;
    document.querySelectorAll('[data-show]').forEach((b) => b.classList.toggle('on', b === btn));
    applyFilter();
  });
  sel.onchange = () => { rule = sel.value; sel.classList.toggle('on', !!rule); applyFilter(); };
  window.__psetcheck.rules = rules;

  // Orbit around the point under the cursor: right-click on the model and that spot becomes the pivot.
  // Turntable like Rhino: left/right turns around the vertical axis, up/down tilts around the screen's horizontal axis.
  const UP = new THREE.Vector3(0, 1, 0), qa = new THREE.Quaternion(), qb = new THREE.Quaternion(), tmpV = new THREE.Vector3();
  const pivotDot = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), new THREE.MeshBasicMaterial({ color: 0xFF8AD8, depthTest: false }));
  pivotDot.renderOrder = 10; pivotDot.visible = false; scene.add(pivotDot);
  let orbit = null;
  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.button !== 2 || e.shiftKey || e.ctrlKey || e.metaKey) return;
    pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const hit = raycaster.intersectObjects(Object.values(meshes).filter((m) => m.visible), false)[0];
    const pivot = hit ? hit.point.clone() : controls.target.clone();
    orbit = { x: e.clientX, y: e.clientY, pivot };
    pivotDot.position.copy(pivot); pivotDot.scale.setScalar(camera.position.distanceTo(pivot) * 0.006); pivotDot.visible = true;
    renderer.domElement.setPointerCapture(e.pointerId); render();
  });
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (!orbit) return;
    const k = 2 * Math.PI / renderer.domElement.clientHeight * 0.9;
    const yaw = -(e.clientX - orbit.x) * k, pitch = -(e.clientY - orbit.y) * k;
    orbit.x = e.clientX; orbit.y = e.clientY;
    const right = tmpV.set(1, 0, 0).applyQuaternion(camera.quaternion);
    qa.setFromAxisAngle(UP, yaw); qb.setFromAxisAngle(right, pitch);
    const q = qa.clone().multiply(qb);
    // don't tilt over the top or below the bottom (would flip the view)
    const newUp = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion).applyQuaternion(q);
    if (newUp.y < 0.02) q.copy(qa);
    const P = orbit.pivot;
    camera.position.sub(P).applyQuaternion(q).add(P);
    controls.target.sub(P).applyQuaternion(q).add(P);
    camera.quaternion.premultiply(q);
    // keep the horizon level: no sideways roll, ever (removes tiny rounding drift too)
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    camera.up.set(0, 1, 0); camera.lookAt(tmpV.copy(camera.position).add(fwd));
    pivotDot.scale.setScalar(camera.position.distanceTo(P) * 0.006);
    render();
  });
  const endOrbit = () => { if (!orbit) return; orbit = null; pivotDot.visible = false; controls.update(); render(); };
  renderer.domElement.addEventListener('pointerup', endOrbit);
  renderer.domElement.addEventListener('pointercancel', endOrbit);
  addEventListener('keydown', (e) => { if (e.key === 'Home') fit(); });

  addEventListener('resize', () => {
    camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); render();
  });

  // For automated tests: screen position of an element's centre (used to click a known element)
  window.__psetcheck.screenPointOf = (id) => {
    const c = new THREE.Vector3(); let k = 0;
    for (const mesh of Object.values(meshes)) {
      const ids = mesh.userData.ids, pos = mesh.geometry.attributes.position.array;
      for (let i = 0; i < ids.length; i++) if (ids[i] === id) { c.x += pos[i * 3]; c.y += pos[i * 3 + 1]; c.z += pos[i * 3 + 2]; k++; }
    }
    if (!k) return null;
    c.divideScalar(k); model.localToWorld(c); c.project(camera);
    return [(c.x + 1) / 2 * innerWidth, (1 - c.y) / 2 * innerHeight];
  };
}

main().catch((err) => {
  console.error(err);
  setLoading('Error: ' + err.message, 0);
  window.__psetcheck = { error: String(err) };
  console.log('PSETCHECK_TIMINGS ' + JSON.stringify(window.__psetcheck));
});
