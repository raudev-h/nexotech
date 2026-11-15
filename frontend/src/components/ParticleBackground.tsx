import { useEffect, useRef } from 'react'

interface ParticleBackgroundProps {
  particleCount?: number
  className?: string
  overlayClassName?: string
}

interface Particle {
  x: number
  y: number
  vx: number
  vy: number
  radius: number
  opacity: number
}

const DEFAULT_PARTICLE_COUNT = 25
const PARTICLE_RGB = '255, 255, 255'

function createParticles(width: number, height: number, count: number): Particle[] {
  return Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    vx: (Math.random() - 0.5) * 0.6,
    vy: (Math.random() - 0.5) * 0.6,
    radius: Math.random() * 1.6 + 0.6,
    opacity: Math.random() * 0.5 + 0.15,
  }))
}

export function ParticleBackground({
  particleCount = DEFAULT_PARTICLE_COUNT,
  className = '',
  overlayClassName = 'bg-slate-950/50',
}: ParticleBackgroundProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) {
      return
    }

    const canvasElement: HTMLCanvasElement = canvas

    const reducedMotionQuery =
      typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)')
        : null

    let context: CanvasRenderingContext2D | null = null
    let particles: Particle[] = []
    let width = 0
    let height = 0
    let frameId: number | null = null

    function draw() {
      if (!context) {
        return
      }

      context.clearRect(0, 0, width, height)

      for (const particle of particles) {
        context.beginPath()
        context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2)
        context.fillStyle = `rgba(${PARTICLE_RGB}, ${particle.opacity})`
        context.fill()
      }
    }

    function step() {
      for (const particle of particles) {
        particle.x += particle.vx
        particle.y += particle.vy

        if (particle.x < -particle.radius) {
          particle.x = width + particle.radius
        } else if (particle.x > width + particle.radius) {
          particle.x = -particle.radius
        }

        if (particle.y < -particle.radius) {
          particle.y = height + particle.radius
        } else if (particle.y > height + particle.radius) {
          particle.y = -particle.radius
        }
      }

      draw()
      frameId = requestAnimationFrame(step)
    }

    function stop() {
      if (frameId !== null) {
        cancelAnimationFrame(frameId)
        frameId = null
      }
    }

    function start() {
      if (frameId !== null || document.hidden || reducedMotionQuery?.matches) {
        return
      }
      frameId = requestAnimationFrame(step)
    }

    function resize() {
      const rect = canvasElement.getBoundingClientRect()

      if (rect.width === 0 || rect.height === 0) {
        return
      }

      context = context ?? canvasElement.getContext('2d')

      if (!context) {
        return
      }

      const dpr = window.devicePixelRatio || 1
      width = rect.width
      height = rect.height
      canvasElement.width = Math.round(width * dpr)
      canvasElement.height = Math.round(height * dpr)
      context.setTransform(dpr, 0, 0, dpr, 0, 0)

      particles = createParticles(width, height, particleCount)

      stop()
      draw()
      start()
    }

    function handleVisibilityChange() {
      if (document.hidden) {
        stop()
      } else {
        start()
      }
    }

    function handleReducedMotionChange() {
      stop()
      draw()
      start()
    }

    resize()

    window.addEventListener('resize', resize)
    document.addEventListener('visibilitychange', handleVisibilityChange)

    if (reducedMotionQuery) {
      reducedMotionQuery.addEventListener('change', handleReducedMotionChange)
    }

    return () => {
      stop()
      window.removeEventListener('resize', resize)
      document.removeEventListener('visibilitychange', handleVisibilityChange)

      if (reducedMotionQuery) {
        reducedMotionQuery.removeEventListener('change', handleReducedMotionChange)
      }
    }
  }, [particleCount])

  return (
    <div
      className={`pointer-events-none absolute inset-0 z-0 overflow-hidden ${className}`}
      aria-hidden="true"
    >
      <div className={`absolute inset-0 ${overlayClassName}`} />
      <canvas ref={canvasRef} className="relative h-full w-full" />
    </div>
  )
}
