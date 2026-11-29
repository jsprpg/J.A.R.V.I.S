/* Visionneuse de modèles 3D (glb, gltf, stl, obj, fbx, ply) pour les onglets du logiciel — three.js (MIT). */
import * as THREE from './vendor/three/build/three.module.js';
import { OrbitControls } from './vendor/three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from './vendor/three/examples/jsm/loaders/GLTFLoader.js';
import { STLLoader } from './vendor/three/examples/jsm/loaders/STLLoader.js';
import { OBJLoader } from './vendor/three/examples/jsm/loaders/OBJLoader.js';
import { FBXLoader } from './vendor/three/examples/jsm/loaders/FBXLoader.js';
import { PLYLoader } from './vendor/three/examples/jsm/loaders/PLYLoader.js';
import { RoomEnvironment } from './vendor/three/examples/jsm/environments/RoomEnvironment.js';

const DEFAULT_MAT = () => new THREE.MeshStandardMaterial({ color: 0xb9c4d4, roughness: 0.55, metalness: 0.1 });

function load(url, ext) {
  return new Promise((resolve, reject) => {
    const fail = (e) => reject(new Error(e && e.message ? e.message : 'Fichier 3D illisible'));
    if (ext === 'glb' || ext === 'gltf') {
      new GLTFLoader().load(url, (g) => resolve({ object: g.scene, clips: g.animations || [] }), undefined, fail);
    } else if (ext === 'stl') {
      new STLLoader().load(url, (geo) => {
        geo.computeVertexNormals();
        const mat = geo.hasColors ? new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6 }) : DEFAULT_MAT();
        resolve({ object: new THREE.Mesh(geo, mat), clips: [], zUp: true });
      }, undefined, fail);
    } else if (ext === 'ply') {
      new PLYLoader().load(url, (geo) => {
        geo.computeVertexNormals();
        const mat = geo.getAttribute('color') ? new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6 }) : DEFAULT_MAT();
        resolve({ object: new THREE.Mesh(geo, mat), clips: [], zUp: true });
      }, undefined, fail);
    } else if (ext === 'obj') {
      new OBJLoader().load(url, (obj) => {
        obj.traverse((o) => { if (o.isMesh && (!o.material || o.material.type === 'MeshPhongMaterial')) o.material = DEFAULT_MAT(); });
        resolve({ object: obj, clips: [] });
      }, undefined, fail);
    } else if (ext === 'fbx') {
      new FBXLoader().load(url, (obj) => resolve({ object: obj, clips: obj.animations || [] }), undefined, fail);
    } else {
      reject(new Error('Format 3D non pris en charge : ' + ext));
    }
  });
}

function stats(object) {
  let meshes = 0, tris = 0;
  object.traverse((o) => {
    if (!o.isMesh || !o.geometry) return;
    meshes += 1;
    const g = o.geometry;
    tris += g.index ? g.index.count / 3 : (g.getAttribute('position') ? g.getAttribute('position').count / 3 : 0);
  });
  return { meshes, tris: Math.round(tris) };
}

function mount(container, url, ext) {
  ext = String(ext || '').toLowerCase().replace(/^\./, '');
  const wrap = document.createElement('div');
  wrap.className = 'model-wrap';
  const bar = document.createElement('div');
  bar.className = 'model-bar';
  const info = document.createElement('div');
  info.className = 'model-info';
  info.textContent = 'Chargement du modèle…';
  wrap.appendChild(bar);
  wrap.appendChild(info);
  container.appendChild(wrap);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  wrap.insertBefore(renderer.domElement, bar);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0d1522);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.add(new THREE.HemisphereLight(0xdfe9ff, 0x1a2030, 0.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(3, 5, 4);
  scene.add(sun);

  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1000);
  camera.position.set(2, 1.5, 2.5);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.autoRotateSpeed = 1.2;

  let model = null, grid = null, mixer = null, disposed = false, home = null, wire = false;
  const clock = new THREE.Clock();

  function frame() {
    if (!model) return;
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(size.length() / 2, 1e-3);
    const dist = radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.1;
    const dir = new THREE.Vector3(1, 0.75, 1.25).normalize();
    camera.position.copy(center).addScaledVector(dir, dist);
    camera.near = dist / 200;
    camera.far = dist * 50;
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.update();
    home = { pos: camera.position.clone(), target: center.clone() };
    return { size, radius, box };
  }

  function resize() {
    const w = wrap.clientWidth || 1, h = wrap.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize);
  ro.observe(wrap);
  resize();

  function loop() {
    if (disposed) return;
    requestAnimationFrame(loop);
    if (mixer) mixer.update(clock.getDelta());
    controls.update();
    renderer.render(scene, camera);
  }
  loop();

  const btn = (label, title, fn) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn small-btn';
    b.textContent = label;
    b.title = title;
    b.onclick = () => fn(b);
    bar.appendChild(b);
    return b;
  };
  btn('Recentrer', 'Revenir à la vue de départ', () => {
    if (home) { camera.position.copy(home.pos); controls.target.copy(home.target); controls.update(); }
  });
  btn('Rotation auto', 'Faire tourner le modèle', (b) => { controls.autoRotate = !controls.autoRotate; b.classList.toggle('on', controls.autoRotate); });
  btn('Fil de fer', 'Afficher le maillage', (b) => {
    wire = !wire;
    b.classList.toggle('on', wire);
    model && model.traverse((o) => { if (o.isMesh) [].concat(o.material).forEach((m) => { m.wireframe = wire; }); });
  });
  btn('Fond clair', 'Changer la couleur du fond', (b) => {
    const light = !b.classList.contains('on');
    b.classList.toggle('on', light);
    scene.background = new THREE.Color(light ? 0xe8edf3 : 0x0d1522);
  });

  load(url, ext).then(({ object, clips, zUp }) => {
    if (disposed) return;
    if (zUp) object.rotation.x = -Math.PI / 2;          // STL / PLY : souvent Z vers le haut
    model = object;
    scene.add(object);
    const f = frame();
    const s = stats(object);
    const span = Math.max(f.size.x, f.size.z, 0.1);
    grid = new THREE.GridHelper(span * 3, 30, 0x3a4c66, 0x1e2a3c);
    grid.position.y = f.box.min.y;
    scene.add(grid);
    if (clips.length) {
      mixer = new THREE.AnimationMixer(object);
      clips.forEach((c) => mixer.clipAction(c).play());
    }
    const unit = (v) => (v >= 1 ? v.toFixed(2) + ' m' : (v * 100).toFixed(1) + ' cm');
    info.textContent = `${s.meshes} maillage(s) · ${s.tris.toLocaleString('fr-FR')} triangles · ` +
      `${unit(f.size.x)} × ${unit(f.size.z)} × ${unit(f.size.y)}` + (clips.length ? ` · ${clips.length} animation(s)` : '') +
      ' — glisser pour tourner, molette pour zoomer, clic droit pour déplacer';
  }).catch((e) => {
    info.textContent = 'Impossible d’afficher ce modèle : ' + e.message;
    info.classList.add('err');
  });

  return {
    dispose() {
      disposed = true;
      ro.disconnect();
      controls.dispose();
      scene.traverse((o) => {
        if (o.geometry) o.geometry.dispose();
        if (o.material) [].concat(o.material).forEach((m) => m.dispose && m.dispose());
      });
      pmrem.dispose();
      renderer.dispose();
      renderer.forceContextLoss && renderer.forceContextLoss();
      wrap.remove();
    },
  };
}

window.Jarvis3D = { mount };
window.dispatchEvent(new Event('jarvis3d-ready'));
