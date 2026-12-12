import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Octree } from 'three/addons/math/Octree.js';
import { Capsule } from 'three/addons/math/Capsule.js';
import './style.css';

const app = document.querySelector('#app');
const loading = document.querySelector('#loading');
const startPanel = document.querySelector('#start');
const status = document.querySelector('#status');
const crosshair = document.querySelector('#crosshair');
const interactButton = document.querySelector('#interact');
const enterButton = document.querySelector('#enter');
const photosToggle = document.querySelector('#photos-toggle');
const photosPanel = document.querySelector('#photos-panel');
const photosClose = document.querySelector('#photos-close');
const roomPhoto = document.querySelector('#room-photo');
const roomName = document.querySelector('#room-name');
const roomPhotoList = document.querySelector('#room-photo-list');

const roomPhotos = [
  { name: 'Séjour', file: 'sejour.jpg', alt: 'Séjour avec canapé bleu, table basse en chêne et grande baie vitrée' },
  { name: 'Cuisine', file: 'cuisine.jpg', alt: 'Cuisine blanche avec plan de travail anthracite et table en chêne' },
  { name: 'Chambre 1', file: 'chambre-1.jpg', alt: 'Chambre avec lit double, linge clair et mobilier en chêne' },
  { name: 'Chambre 2', file: 'chambre-2.jpg', alt: 'Seconde chambre avec lit double et linge sable et blanc' },
  { name: 'Salle de bain', file: 'salle-de-bain.jpg', alt: 'Salle de bain avec douche vitrée, meuble vasque en chêne et carrelage clair' },
];
const photoBase = `${import.meta.env.BASE_URL}photos/`;

function selectRoomPhoto(room, selectedButton) {
  roomPhoto.src = `${photoBase}${room.file}`;
  roomPhoto.alt = room.alt;
  roomName.textContent = room.name;
  roomPhotoList.querySelectorAll('button').forEach((button) => {
    button.setAttribute('aria-pressed', String(button === selectedButton));
  });
}

roomPhotos.forEach((room, index) => {
  const button = document.createElement('button');
  button.className = 'room-photo-choice';
  button.type = 'button';
  button.setAttribute('aria-pressed', String(index === 0));
  button.setAttribute('aria-label', `Afficher la photo : ${room.name}`);
  button.innerHTML = `<img src="${photoBase}${room.file}" alt="" loading="lazy"><span>${room.name}</span>`;
  button.addEventListener('click', () => selectRoomPhoto(room, button));
  roomPhotoList.append(button);
});
selectRoomPhoto(roomPhotos[0], roomPhotoList.querySelector('button'));

function closePhotos() {
  photosPanel.classList.add('hidden');
  photosToggle.setAttribute('aria-expanded', 'false');
}

photosToggle.addEventListener('click', () => {
  const isOpen = !photosPanel.classList.contains('hidden');
  photosPanel.classList.toggle('hidden', isOpen);
  photosToggle.setAttribute('aria-expanded', String(!isOpen));
});
photosClose.addEventListener('click', closePhotos);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9ca9a2);
scene.fog = new THREE.Fog(0x9ca9a2, 24, 65);
scene.up.set(0, 1, 0);

const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.1, 120);
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
app.prepend(renderer.domElement);

scene.add(new THREE.HemisphereLight(0xffffff, 0x77705e, 1.45));
const sun = new THREE.DirectionalLight(0xfff0d9, 2.6);
sun.position.set(-5, 12, 8);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -18;
sun.shadow.camera.right = 18;
sun.shadow.camera.top = 18;
sun.shadow.camera.bottom = -18;
sun.shadow.normalBias = 0.035;
sun.shadow.bias = -0.00015;
scene.add(sun);

let worldOctree = new Octree();
const player = new Capsule(
  new THREE.Vector3(0, 0.35, 0),
  new THREE.Vector3(0, 1.35, 0),
  0.32,
);
const velocity = new THREE.Vector3();
const direction = new THREE.Vector3();
const keys = new Set();
let onFloor = false;
let modelReady = false;
let tourActive = false;
let dragging = false;
let lastPointer = null;
let yaw = 0;
let pitch = 0;
let collisionRoot = null;
const doors = [];
const raycaster = new THREE.Raycaster();
const pointerNdc = new THREE.Vector2();

const loader = new GLTFLoader();
loader.load(
  `${import.meta.env.BASE_URL}models/maison_test.glb`,
  (gltf) => {
    const house = gltf.scene;
    house.updateMatrixWorld(true);
    house.traverse((object) => {
      if (object.isMesh) {
        object.castShadow = true;
        object.receiveShadow = true;
      }
    });
    scene.add(house);

    const doorNodes = [];
    house.traverse((object) => {
      const cleanName = object.name.replaceAll('_', ' ');
      if (object.isMesh && cleanName.startsWith('Porte ')) doorNodes.push(object);
    });
    for (const mesh of doorNodes) {
      const originalWorld = mesh.matrixWorld.clone();
      mesh.geometry.computeBoundingBox();
      const box = mesh.geometry.boundingBox;
      const hingeLocal = new THREE.Vector3(box.min.x, (box.min.y + box.max.y) / 2, (box.min.z + box.max.z) / 2);
      const hingeWorld = mesh.localToWorld(hingeLocal.clone());
      mesh.parent.remove(mesh);

      const pivot = new THREE.Group();
      pivot.name = `${mesh.name} - pivot`;
      pivot.position.copy(hingeWorld);
      scene.add(pivot);
      pivot.updateMatrixWorld(true);
      pivot.add(mesh);
      const relative = pivot.matrixWorld.clone().invert().multiply(originalWorld);
      relative.decompose(mesh.position, mesh.quaternion, mesh.scale);
      mesh.matrixAutoUpdate = true;

      const initialOpen = mesh.name.includes('entrée');
      const openAngle = Math.PI / 2;
      pivot.rotation.y = initialOpen ? openAngle : 0;
      doors.push({ mesh, pivot, open: initialOpen, target: initialOpen ? openAngle : 0, openAngle });
    }

    collisionRoot = new THREE.Group();
    house.updateMatrixWorld(true);
    house.traverse((object) => {
      if (!object.isMesh || doorNodes.includes(object)) return;
      const proxy = object.clone();
      proxy.matrix.copy(object.matrixWorld);
      proxy.matrixAutoUpdate = false;
      proxy.visible = false;
      collisionRoot.add(proxy);
    });
    const bounds = new THREE.Box3().setFromObject(house);
    addSafetyBoundary(bounds);
    scene.add(collisionRoot);
    collisionRoot.updateMatrixWorld(true);
    updateCollisionTree();

    const size = bounds.getSize(new THREE.Vector3());
    // The Blender export is Z-up; the glTF loader presents it in Three.js Y-up.
    // Start just in front of the first interior door so the interaction is discoverable.
    player.start.set(-2.2, 0.35, 3.0);
    player.end.set(-2.2, 1.35, 3.0);
    camera.position.copy(player.end);
    yaw = 0;
    pitch = 0;
    camera.rotation.set(pitch, yaw, 0, 'YXZ');

    modelReady = true;
    loading.classList.add('hidden');
    startPanel.classList.remove('hidden');
    status.textContent = `Maquette chargée · ${size.x.toFixed(1)} × ${size.z.toFixed(1)} m`;
    status.classList.remove('hidden');
  },
  undefined,
  (error) => {
    console.error(error);
    loading.textContent = 'Impossible de charger le GLB. Vérifiez le fichier public/models/maison_test.glb.';
  },
);

enterButton.addEventListener('click', () => {
  if (!modelReady) return;
  tourActive = true;
  startPanel.classList.add('hidden');
  crosshair.classList.remove('hidden');
  interactButton.classList.remove('hidden');
  status.textContent = 'Visite active · ZQSD/WASD · viser une porte puis E · clic-glissé · Échap pour quitter';
});
renderer.domElement.addEventListener('pointerdown', (event) => {
  if (!tourActive) return;
  dragging = true;
  lastPointer = { x: event.clientX, y: event.clientY, moved: false };
  renderer.domElement.setPointerCapture(event.pointerId);
});
renderer.domElement.addEventListener('pointermove', (event) => {
  if (!dragging || !tourActive || !lastPointer) return;
  const dx = event.clientX - lastPointer.x;
  const dy = event.clientY - lastPointer.y;
  if (Math.abs(dx) + Math.abs(dy) > 2) lastPointer.moved = true;
  yaw -= dx * 0.0025;
  pitch -= dy * 0.0025;
  pitch = THREE.MathUtils.clamp(pitch, -Math.PI / 2.8, Math.PI / 2.8);
  lastPointer.x = event.clientX;
  lastPointer.y = event.clientY;
  camera.rotation.set(pitch, yaw, 0, 'YXZ');
});
renderer.domElement.addEventListener('pointerup', (event) => {
  if (dragging && lastPointer && !lastPointer.moved) toggleDoorAt(event.clientX, event.clientY);
  dragging = false;
  lastPointer = null;
});

window.addEventListener('keydown', (event) => {
  keys.add(event.code);
  if (event.code === 'KeyE' && tourActive) toggleDoorInFront();
  if (event.code === 'Escape' && !photosPanel.classList.contains('hidden')) {
    closePhotos();
    return;
  }
  if (event.code === 'Escape' && tourActive) {
    tourActive = false;
    dragging = false;
    startPanel.classList.remove('hidden');
    crosshair.classList.add('hidden');
    interactButton.classList.add('hidden');
    status.textContent = `Maquette chargée · visite en pause`;
  }
});
window.addEventListener('keyup', (event) => keys.delete(event.code));

function getForward() {
  camera.getWorldDirection(direction);
  direction.y = 0;
  return direction.normalize();
}

function getSide() {
  return getForward().clone().cross(camera.up).normalize();
}

function updateCollisionTree() {
  const root = collisionRoot.clone(true);
  for (const door of doors) {
    if (door.open) continue;
    door.pivot.updateMatrixWorld(true);
    const proxy = door.mesh.clone();
    proxy.matrix.copy(door.mesh.matrixWorld);
    proxy.matrixAutoUpdate = false;
    root.add(proxy);
  }
  root.updateMatrixWorld(true);
  worldOctree = new Octree().fromGraphNode(root);
}

function addSafetyBoundary(bounds) {
  const margin = 3.5;
  const wallHeight = 2.4;
  const wallThickness = 0.3;
  const minX = bounds.min.x - margin;
  const maxX = bounds.max.x + margin;
  const minZ = bounds.min.z - margin;
  const maxZ = bounds.max.z + margin;
  const centerX = (minX + maxX) / 2;
  const centerZ = (minZ + maxZ) / 2;
  const floorY = bounds.min.y + 0.02;
  const floorMaterial = new THREE.MeshStandardMaterial({ color: 0xaaa18e, roughness: 1 });
  const wallMaterial = new THREE.MeshStandardMaterial({ color: 0xd0c3ad, roughness: 1 });

  const floor = new THREE.Mesh(
    new THREE.BoxGeometry(maxX - minX, 0.2, maxZ - minZ),
    floorMaterial,
  );
  floor.name = 'Safety ground';
  floor.receiveShadow = true;
  floor.position.set(centerX, floorY - 0.1, centerZ);
  collisionRoot.add(floor);

  const makeWall = (name, width, depth, x, z) => {
    const wall = new THREE.Mesh(
      new THREE.BoxGeometry(width, wallHeight, depth),
      wallMaterial,
    );
    wall.name = name;
    wall.castShadow = true;
    wall.receiveShadow = true;
    wall.position.set(x, floorY + wallHeight / 2, z);
    collisionRoot.add(wall);
  };

  const interiorWidth = maxX - minX - wallThickness * 2;
  const interiorDepth = maxZ - minZ - wallThickness * 2;
  makeWall('Safety boundary north', interiorWidth, wallThickness, centerX, minZ + wallThickness / 2);
  makeWall('Safety boundary south', interiorWidth, wallThickness, centerX, maxZ - wallThickness / 2);
  makeWall('Safety boundary west', wallThickness, maxZ - minZ, minX + wallThickness / 2, centerZ);
  makeWall('Safety boundary east', wallThickness, maxZ - minZ, maxX - wallThickness / 2, centerZ);
}

function toggleDoorAt(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointerNdc.set(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
  raycaster.setFromCamera(pointerNdc, camera);
  const hit = raycaster.intersectObjects(doors.map((door) => door.mesh), false)[0];
  if (!hit || hit.distance > 2.5) return;
  toggleDoor(hit.object);
}

function toggleDoorInFront() {
  if (!doors.length) {
    status.textContent = 'Aucune porte reconnue dans le GLB';
    return;
  }
  const forward = camera.getWorldDirection(new THREE.Vector3());
  let candidate = null;
  let bestDistance = Infinity;
  for (const door of doors) {
    const center = door.mesh.getWorldPosition(new THREE.Vector3());
    const offset = center.sub(camera.position);
    const distance = offset.length();
    if (distance > 2.8) continue;
    const alignment = offset.normalize().dot(forward);
    if (alignment > 0.82 && distance < bestDistance) {
      candidate = door.mesh;
      bestDistance = distance;
    }
  }
  if (candidate) {
    toggleDoor(candidate);
    return;
  }
  raycaster.setFromCamera(new THREE.Vector2(0, 0), camera);
  const hit = raycaster.intersectObjects(doors.map((door) => door.mesh), false)[0];
  if (hit && hit.distance <= 2.8) {
    toggleDoor(hit.object);
    return;
  }
  status.textContent = `Aucune porte à portée · ${doors.length} détectées`;
}

function toggleDoor(mesh) {
  const door = doors.find((item) => item.mesh === mesh);
  if (!door) return;
  door.open = !door.open;
  door.target = door.open ? door.openAngle : 0;
  status.textContent = `${door.mesh.name.replaceAll('_', ' ').replace('Porte ', '')} · ${door.open ? 'ouverte' : 'fermée'}`;
}

interactButton.addEventListener('click', toggleDoorInFront);

function movePlayer(delta) {
  const forward = Number(keys.has('KeyW') || keys.has('KeyZ')) - Number(keys.has('KeyS'));
  const side = Number(keys.has('KeyD')) - Number(keys.has('KeyA') || keys.has('KeyQ'));
  const move = new THREE.Vector3();
  if (forward) move.addScaledVector(getForward(), forward);
  if (side) move.addScaledVector(getSide(), side);
  if (move.lengthSq()) move.normalize().multiplyScalar(5.2 * delta);

  player.translate(move);
  if (keys.has('Space') && onFloor) {
    velocity.y = 6.5;
    onFloor = false;
  }

  if (!onFloor) velocity.y -= 20 * delta;
  player.translate(new THREE.Vector3(velocity.x * delta, velocity.y * delta, velocity.z * delta));

  const hit = worldOctree.capsuleIntersect(player);
  onFloor = false;
  if (hit) {
    onFloor = hit.normal.y > 0;
    if (!onFloor) velocity.y = Math.max(0, velocity.y);
    player.translate(hit.normal.multiplyScalar(hit.depth));
  }
  camera.position.copy(player.end);
}

let previous = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  const delta = Math.min((now - previous) / 1000, 0.05);
  previous = now;
  let doorsSettled = false;
  for (const door of doors) {
    const difference = door.target - door.pivot.rotation.y;
    if (Math.abs(difference) > 0.01) {
      door.pivot.rotation.y += difference * Math.min(1, delta * 7);
    } else if (door.pivot.rotation.y !== door.target) {
      door.pivot.rotation.y = door.target;
      doorsSettled = true;
    }
  }
  if (doorsSettled) updateCollisionTree();
  if (tourActive && modelReady) movePlayer(delta);
  renderer.render(scene, camera);
}
requestAnimationFrame(animate);

window.addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});
