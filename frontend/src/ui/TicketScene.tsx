/**
 * A 3D ticket floating in the hero circle: glossy black card, chrome edges, lavender print.
 * Follows the 3d-materials skill: a room environment to reflect, sRGB output and one tone mapper.
 * Loaded lazily (three.js is large); renders nothing where WebGL is missing (tests, old devices).
 */
import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { hasWebGL } from './webgl'

const WIDTH = 3.2
const HEIGHT = 1.6
const NOTCH_X = 0.75 // where the stub tears off

function ticketShape(): THREE.Shape {
  const [x, y, corner, notch] = [WIDTH / 2, HEIGHT / 2, 0.14, 0.16]
  const s = new THREE.Shape()
  s.moveTo(-x + corner, -y)
  s.lineTo(NOTCH_X - notch, -y)
  s.absarc(NOTCH_X, -y, notch, Math.PI, 0, true) // bite out of the bottom edge
  s.lineTo(x - corner, -y)
  s.quadraticCurveTo(x, -y, x, -y + corner)
  s.lineTo(x, y - corner)
  s.quadraticCurveTo(x, y, x - corner, y)
  s.lineTo(NOTCH_X + notch, y)
  s.absarc(NOTCH_X, y, notch, 0, Math.PI, true) // and out of the top edge
  s.lineTo(-x + corner, y)
  s.quadraticCurveTo(-x, y, -x, y - corner)
  s.lineTo(-x, -y + corner)
  s.quadraticCurveTo(-x, -y, -x + corner, -y)
  return s
}

async function printTexture(label: string): Promise<THREE.CanvasTexture> {
  await document.fonts.load('400 200px "Bebas Neue"').catch(() => {})
  const canvas = document.createElement('canvas')
  canvas.width = 2048
  canvas.height = 1024
  const g = canvas.getContext('2d')!
  const px = (u: number) => ((u + WIDTH / 2) / WIDTH) * canvas.width // ticket x -> canvas x
  g.fillStyle = '#c9b6f2'
  g.font = '400 300px "Bebas Neue", sans-serif'
  g.fillText(label, 120, 560)
  g.font = '400 110px "Bebas Neue", sans-serif'
  g.fillStyle = '#ffffff'
  g.fillText('Admit one', 124, 760)
  g.save() // the stub: rotated number
  g.translate(px(NOTCH_X) + 260, 512)
  g.rotate(-Math.PI / 2)
  g.textAlign = 'center'
  g.fillStyle = '#c9b6f2'
  g.fillText('No. 0001', 0, 40)
  g.restore()
  g.strokeStyle = 'rgba(255,255,255,0.6)' // perforation
  g.lineWidth = 8
  g.setLineDash([22, 22])
  g.beginPath()
  g.moveTo(px(NOTCH_X), 110)
  g.lineTo(px(NOTCH_X), 914)
  g.stroke()
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 8
  // ShapeGeometry UVs are in ticket units; map them onto the 0..1 canvas.
  texture.repeat.set(1 / WIDTH, 1 / HEIGHT)
  texture.offset.set(0.5, 0.5)
  return texture
}

export default function TicketScene({ label = 'Tickets' }: { label?: string }) {
  const host = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = host.current
    if (!container || !hasWebGL()) return
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.AgXToneMapping
    container.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    scene.environment = environment
    scene.environmentIntensity = 0.55 // a bright room turns glossy black grey; keep the card dark

    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 50)
    camera.position.set(0, 0, 7.5)

    const shape = ticketShape()
    const body = new THREE.ExtrudeGeometry(shape, {
      depth: 0.05,
      bevelEnabled: true,
      bevelThickness: 0.03,
      bevelSize: 0.03,
      bevelSegments: 4,
      curveSegments: 24,
    })
    body.center()
    const faces = new THREE.MeshPhysicalMaterial({ color: 0x000000, roughness: 0.55, clearcoat: 0.6, clearcoatRoughness: 0.25 })
    const chrome = new THREE.MeshPhysicalMaterial({ color: 0xffffff, metalness: 1, roughness: 0.12 })
    const ticket = new THREE.Group()
    ticket.add(new THREE.Mesh(body, [faces, chrome])) // group 0: front/back, group 1: sides

    const printGeometry = new THREE.ShapeGeometry(shape, 24)
    // Unlit, so the print keeps its exact colours whatever the lighting.
    const printMaterial = new THREE.MeshBasicMaterial({ transparent: true, toneMapped: false })
    const print = new THREE.Mesh(printGeometry, printMaterial)
    print.position.z = 0.056 // just above the front face
    ticket.add(print)
    let disposed = false
    printTexture(label).then((texture) => {
      if (disposed) return texture.dispose()
      printMaterial.map = texture
      printMaterial.needsUpdate = true
      render()
    })
    scene.add(ticket)

    const pointer = { x: 0, y: 0 }
    const onPointer = (e: PointerEvent) => {
      pointer.x = (e.clientX / window.innerWidth) * 2 - 1
      pointer.y = (e.clientY / window.innerHeight) * 2 - 1
    }
    window.addEventListener('pointermove', onPointer)

    const resize = () => {
      const { clientWidth: w, clientHeight: h } = container
      renderer.setSize(w, h, false)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      render()
    }
    const resizer = new ResizeObserver(resize)
    resizer.observe(container)

    const clock = new THREE.Clock()
    function render() {
      renderer.render(scene, camera)
    }
    function frame() {
      const t = clock.getElapsedTime()
      const grow = Math.min(1, t / 1.2) // eases the ticket in on load
      ticket.scale.setScalar(0.6 + 0.4 * (1 - (1 - grow) ** 3))
      ticket.position.y = Math.sin(t * 1.1) * 0.12
      ticket.rotation.y += (Math.sin(t * 0.45) * 0.55 + pointer.x * 0.5 - ticket.rotation.y) * 0.06
      ticket.rotation.x += (-0.18 + pointer.y * 0.3 - ticket.rotation.x) * 0.06
      ticket.rotation.z = -0.12 + Math.sin(t * 0.7) * 0.04
      render()
    }

    // Only animate while the hero is on screen; reduced motion gets one still frame.
    ticket.rotation.set(-0.18, -0.35, -0.12)
    const visibility = new IntersectionObserver(([entry]) => {
      renderer.setAnimationLoop(entry.isIntersecting && !still ? frame : null)
    })
    visibility.observe(container)
    resize()

    return () => {
      disposed = true
      visibility.disconnect()
      resizer.disconnect()
      window.removeEventListener('pointermove', onPointer)
      renderer.setAnimationLoop(null)
      body.dispose()
      printGeometry.dispose()
      faces.dispose()
      chrome.dispose()
      printMaterial.map?.dispose()
      printMaterial.dispose()
      environment.dispose()
      pmrem.dispose()
      renderer.dispose()
      renderer.domElement.remove()
    }
  }, [label])

  return <div ref={host} aria-hidden className="absolute inset-0 [&>canvas]:size-full" />
}
