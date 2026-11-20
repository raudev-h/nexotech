import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import { MOCK_SKILLS } from '../../test/msw/state'
import { getSkillsRequest } from './skillApi'

describe('cliente del catálogo de habilidades', () => {
  it('carga el catálogo con los tipos generados', async () => {
    const skills = await getSkillsRequest()

    expect(skills).toEqual(MOCK_SKILLS)
    expect(skills[0]?.category).toBe('language')
  })

  it('normaliza un error del servicio', async () => {
    server.use(
      http.get(`${API_URL}/v1/skills`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )

    await expect(getSkillsRequest()).rejects.toMatchObject({
      failure: { code: 'service_unavailable', status: 503 },
    })
  })

  it('permite reintentar después de un fallo de red', async () => {
    server.use(http.get(`${API_URL}/v1/skills`, () => HttpResponse.error()))

    await expect(getSkillsRequest()).rejects.toMatchObject({
      failure: { code: 'network', status: null },
    })

    server.resetHandlers()
    await expect(getSkillsRequest()).resolves.toEqual(MOCK_SKILLS)
  })
})
