/* Vue 3D orientable de la scène construite par l'IA 3D (glb exporté par Blender) — three.js (MIT). */
import * as THREE from '../vendor/three/build/three.module.js';
import { OrbitControls } from '../vendor/three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from '../vendor/three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from '../vendor/three/examples/jsm/environments/RoomEnvironment.js';

export function mount(el) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  el.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 5000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  const grid = new THREE.GridHelper(20, 40, 0x335577, 0x1a2a40);
  scene.add(grid);
  let current = null, lastUrl = '', firstFrame = true;

  const resize = () => {
    const w = el.clientWidth || 1, h = el.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(el);
  resize();

  function frame(obj) {
    const box = new THREE.Box3().setFromObject(obj);
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3()).length() || 1;
    const center = box.getCenter(new THREE.Vector3());
    controls.target.copy(center);
    camera.position.copy(center).add(new THREE.Vector3(1, 0.7, 1).normalize().multiplyScalar(size * 1.2));
    camera.near = size / 500; camera.far = size * 50;
    camera.updateProjectionMatrix();
    grid.position.y = box.min.y;
  }

  function show(url) {
    new GLTFLoader().load(url, (g) => {
      if (current) {
        scene.remove(current);
        current.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); [].concat(o.material).forEach((m) => m.dispose()); } });
      }
      current = g.scene;
      current.traverse((o) => { if (o.isCamera || o.isLight) o.visible = false; });
      scene.add(current);
      if (firstFrame) { frame(current); firstFrame = false; }      // ensuite, l'utilisateur garde son point de vue
      if (lastUrl) URL.revokeObjectURL(lastUrl);
      lastUrl = url;
    }, undefined, (e) => console.error('glb', e));
  }

  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
  return { show, reframe: () => current && frame(current) };
}
