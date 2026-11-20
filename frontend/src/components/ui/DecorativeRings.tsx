/**
 * Aros finos concéntricos del estilo banner (T-FE-17b.03), fijos a la derecha
 * detrás de la persona de la foto. Solo decoración: ni se anuncian ni capturan
 * el puntero, y desde 1024 px, donde hay hueco a la derecha.
 */
export function DecorativeRings() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-[4] hidden overflow-hidden lg:block"
    >
      <div
        data-ring=""
        className="absolute top-1/2 left-[72%] aspect-square w-[46vw] -translate-x-1/2 -translate-y-1/2 rounded-full border border-fg/25"
      />
      <div
        data-ring=""
        className="absolute top-[42%] left-[68%] aspect-square w-[64vw] -translate-x-1/2 -translate-y-1/2 rounded-full border border-fg/15"
      />
    </div>
  )
}
