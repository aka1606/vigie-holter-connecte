import { useEffect, useRef } from 'react'
import * as THREE from 'three'

/** Cœur en volume qui bat au rythme donné (battements par minute).
 *  `still` : mesure ancienne ou signal perdu, le cœur reste immobile pour ne pas suggérer du temps réel. */
export function Heart3D({ bpm, size = 120, color = '#e0262f', still = false }: { bpm: number; size?: number; color?: string; still?: boolean }) {
  const host = useRef<HTMLDivElement>(null)
  const bpmRef = useRef(bpm)
  bpmRef.current = bpm

  useEffect(() => {
    const el = host.current!
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.setSize(size, size)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    el.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100)
    camera.position.set(0, 0, 9)

    // Silhouette de cœur extrudée avec un fort biseau pour obtenir un volume arrondi.
    const s = new THREE.Shape()
    s.moveTo(0, -1.9)
    s.bezierCurveTo(-0.6, -1.3, -2.3, -0.4, -2.3, 0.75)
    s.bezierCurveTo(-2.3, 1.8, -1.4, 2.25, -0.85, 2.25)
    s.bezierCurveTo(-0.35, 2.25, -0.05, 1.95, 0, 1.55)
    s.bezierCurveTo(0.05, 1.95, 0.35, 2.25, 0.85, 2.25)
    s.bezierCurveTo(1.4, 2.25, 2.3, 1.8, 2.3, 0.75)
    s.bezierCurveTo(2.3, -0.4, 0.6, -1.3, 0, -1.9)
    const geo = new THREE.ExtrudeGeometry(s, { depth: 0.6, bevelEnabled: true, bevelThickness: 0.75, bevelSize: 0.55, bevelSegments: 16, curveSegments: 48 })
    geo.center()
    const mat = new THREE.MeshPhysicalMaterial({ color, roughness: 0.32, metalness: 0.05, clearcoat: 0.8, clearcoatRoughness: 0.25, sheen: 0.4, sheenColor: new THREE.Color(still ? '#8a9099' : '#ff9aa0') })
    const heart = new THREE.Mesh(geo, mat)
    heart.rotation.set(0.12, -0.32, 0)
    scene.add(heart)

    scene.add(new THREE.HemisphereLight(0xffe9ea, 0x1a0306, 0.9))
    const key = new THREE.DirectionalLight(0xffffff, 2.4)
    key.position.set(-3, 4, 6)
    scene.add(key)
    const rim = new THREE.DirectionalLight(still ? 0x9aa0a8 : 0xff6670, 1.6)
    rim.position.set(4, -2, -4)
    scene.add(rim)

    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let frame = 0, phase = 0, last = performance.now()
    if (still) {
      heart.scale.setScalar(0.82)
      renderer.render(scene, camera)
      return () => { geo.dispose(); mat.dispose(); renderer.dispose(); el.removeChild(renderer.domElement) }
    }
    const loop = (now: number) => {
      const dt = Math.min(0.1, (now - last) / 1000)
      last = now
      phase = (phase + dt * Math.max(20, bpmRef.current) / 60) % 1
      // Double impulsion « lub-dub » : contraction forte puis plus faible.
      const pulse = reduce ? 0 : Math.exp(-((phase - 0.08) ** 2) / 0.002) * 0.13 + Math.exp(-((phase - 0.3) ** 2) / 0.003) * 0.06
      heart.scale.setScalar(0.82 + pulse)
      heart.rotation.y = -0.32 + Math.sin(now / 2400) * 0.12
      renderer.render(scene, camera)
      frame = requestAnimationFrame(loop)
    }
    frame = requestAnimationFrame(loop)
    return () => {
      cancelAnimationFrame(frame)
      geo.dispose(); mat.dispose(); renderer.dispose()
      el.removeChild(renderer.domElement)
    }
  }, [size, color, still])

  return <div ref={host} style={{ width: size, height: size, flex: 'none' }} aria-hidden="true" />
}
