import * as THREE from "./vendor/three/three.module.min.js";

(() => {
  "use strict";

  const canvas = document.getElementById("network-canvas");
  if (!canvas) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let active = !document.body.classList.contains("fx-off");
  let frameId = null;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: false, powerPreference: "low-power" });
  } catch {
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.setSize(window.innerWidth, window.innerHeight);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x04090b, 0.045);
  const camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.1, 120);
  camera.position.set(0, 5, 17);

  const group = new THREE.Group();
  scene.add(group);

  const materialColor = () => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue("--accent").trim());
  const accent = materialColor();
  const grid = new THREE.GridHelper(80, 28, accent, accent);
  grid.material.transparent = true;
  grid.material.opacity = 0.045;
  grid.position.y = -4;
  scene.add(grid);

  const starCount = window.innerWidth < 700 ? 55 : 120;
  const positions = new Float32Array(starCount * 3);
  for (let index = 0; index < positions.length; index += 3) {
    positions[index] = (Math.random() - 0.5) * 60;
    positions[index + 1] = (Math.random() - 0.35) * 35;
    positions[index + 2] = (Math.random() - 0.5) * 50;
  }
  const starGeometry = new THREE.BufferGeometry();
  starGeometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  const starMaterial = new THREE.PointsMaterial({ color: accent, size: 0.025, transparent: true, opacity: 0.2 });
  const stars = new THREE.Points(starGeometry, starMaterial);
  scene.add(stars);

  const clock = new THREE.Clock();
  function animate() {
    if (!active || document.hidden) return;
    const elapsed = clock.getElapsedTime();
    if (!reducedMotion) {
      stars.rotation.y = elapsed * 0.0015;
      camera.position.y = 5 + Math.sin(elapsed * 0.12) * 0.04;
    }
    renderer.render(scene, camera);
    frameId = requestAnimationFrame(animate);
  }

  function recolor() {
    const color = materialColor();
    grid.material.color.set(color);
    starMaterial.color.set(color);
  }

  window.addEventListener("portfolio:theme", recolor);
  window.addEventListener("portfolio:fx", (event) => {
    active = event.detail.active;
    if (active) animate(); else if (frameId) cancelAnimationFrame(frameId);
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && active) animate(); });
  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  animate();
})();
