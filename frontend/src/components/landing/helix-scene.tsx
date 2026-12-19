"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

const RUNGS = 30;
const CROSSES = 7;

function cssColor(name: string, fallback: THREE.Color): THREE.Color {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value ? new THREE.Color(value) : fallback;
}

function buildHelix(primary: THREE.Color, accent: THREE.Color) {
  const group = new THREE.Group();
  const matrix = new THREE.Matrix4();
  const up = new THREE.Vector3(0, 1, 0);
  const strandMaterial = new THREE.MeshStandardMaterial({ color: primary, roughness: 0.28, metalness: 0.15 });
  const rungMaterial = new THREE.MeshStandardMaterial({ color: accent, roughness: 0.4, metalness: 0.1 });
  const nodes = new THREE.InstancedMesh(new THREE.SphereGeometry(0.17, 24, 24), strandMaterial, RUNGS * 2);
  const rungs = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.04, 0.04, 1, 12), rungMaterial, RUNGS);

  for (let index = 0; index < RUNGS; index += 1) {
    const y = (index - RUNGS / 2) * 0.3;
    const angle = index * 0.42;
    const a = new THREE.Vector3(Math.cos(angle) * 1.05, y, Math.sin(angle) * 1.05);
    const b = a.clone().multiply(new THREE.Vector3(-1, 1, -1));
    nodes.setMatrixAt(index * 2, matrix.makeTranslation(a.x, a.y, a.z));
    nodes.setMatrixAt(index * 2 + 1, matrix.makeTranslation(b.x, b.y, b.z));
    const rotation = new THREE.Quaternion().setFromUnitVectors(up, b.clone().sub(a).normalize());
    matrix.compose(new THREE.Vector3(0, y, 0), rotation, new THREE.Vector3(1, a.distanceTo(b), 1));
    rungs.setMatrixAt(index, matrix);
  }
  group.add(nodes, rungs);
  group.rotation.z = -0.32;
  return group;
}

function buildCrosses(primary: THREE.Color) {
  const material = new THREE.MeshStandardMaterial({ color: primary, roughness: 0.35, metalness: 0.1 });
  const bar = new THREE.BoxGeometry(0.46, 0.15, 0.15);
  const post = new THREE.BoxGeometry(0.15, 0.46, 0.15);
  return Array.from({ length: CROSSES }, (_, index) => {
    const cross = new THREE.Group();
    cross.add(new THREE.Mesh(bar, material), new THREE.Mesh(post, material));
    const angle = (index / CROSSES) * Math.PI * 2;
    cross.position.set(Math.cos(angle) * 2.5, Math.sin(angle * 1.7) * 2.6, Math.sin(angle) * 1.6);
    cross.userData = { phase: index * 1.3, baseY: cross.position.y };
    return cross;
  });
}

/** Decorative: never interactive, and the page reads the same without WebGL or scripting. */
export default function HelixScene({ className }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = host.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "low-power" });
    } catch {
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 50);
    camera.position.z = 13;
    scene.add(new THREE.HemisphereLight(0xffffff, 0x8899bb, 2.2));
    const key = new THREE.DirectionalLight(0xffffff, 2.4);
    key.position.set(4, 6, 8);
    scene.add(key);

    const primary = cssColor("--primary", new THREE.Color("royalblue"));
    const accent = cssColor("--accent", new THREE.Color("teal"));
    const rig = new THREE.Group();
    const helix = buildHelix(primary, accent);
    const crosses = buildCrosses(primary);
    rig.add(helix, ...crosses);
    scene.add(rig);

    const pointer = { x: 0, y: 0 };
    const eased = { x: 0, y: 0 };
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const clock = new THREE.Clock();
    let frame = 0;
    let visible = true;

    function draw() {
      const time = reduced ? 0 : clock.getElapsedTime();
      helix.rotation.y = time * 0.32;
      crosses.forEach((cross) => {
        const { phase, baseY } = cross.userData as { phase: number; baseY: number };
        cross.position.y = baseY + Math.sin(time * 0.7 + phase) * 0.22;
        cross.rotation.x = time * 0.35 + phase;
        cross.rotation.y = time * 0.45 + phase;
      });
      eased.x += (pointer.x - eased.x) * 0.05;
      eased.y += (pointer.y - eased.y) * 0.05;
      rig.rotation.y = eased.x * 0.28;
      rig.rotation.x = eased.y * 0.16;
      renderer.render(scene, camera);
    }

    function loop() {
      draw();
      if (visible && !reduced) frame = requestAnimationFrame(loop);
    }

    function start() {
      cancelAnimationFrame(frame);
      loop();
    }

    function resize() {
      const { width, height } = container!.getBoundingClientRect();
      if (!width || !height) return;
      renderer.setSize(width, height);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      const halfWidth = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.z * camera.aspect;
      rig.position.x = camera.aspect > 1.2 ? halfWidth * 0.5 : halfWidth * 0.55;
      rig.scale.setScalar(camera.aspect > 1.2 ? 1.05 : 0.7);
      draw();
    }

    function onPointer(event: PointerEvent) {
      pointer.x = (event.clientX / window.innerWidth - 0.5) * 2;
      pointer.y = (event.clientY / window.innerHeight - 0.5) * 2;
    }

    const sizeObserver = new ResizeObserver(resize);
    sizeObserver.observe(container);
    const viewObserver = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && !document.hidden;
      if (visible) start();
    });
    viewObserver.observe(container);
    const onVisibility = () => {
      visible = !document.hidden;
      if (visible) start();
    };
    document.addEventListener("visibilitychange", onVisibility);
    if (!reduced) window.addEventListener("pointermove", onPointer, { passive: true });
    resize();
    start();

    return () => {
      cancelAnimationFrame(frame);
      sizeObserver.disconnect();
      viewObserver.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pointermove", onPointer);
      scene.traverse((object) => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose();
          (object.material as THREE.Material).dispose();
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  return <div ref={host} aria-hidden="true" className={className} />;
}
