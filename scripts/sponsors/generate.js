import { writeFile } from 'node:fs/promises'
import { fetchList, render } from './wall.js'
import { fetchPatreon } from './patreon.js'
import { SponsorError } from './diagnostics.js'

const { SPONSORKIT_AFDIAN_USER_ID, SPONSORKIT_AFDIAN_TOKEN, AFDIAN_HIDDEN_IDS,
  SPONSORKIT_PATREON_TOKEN, PATREON_HIDDEN_IDS } = process.env
const patreon = process.argv[2] === 'patreon'
let stage = patreon ? 'Patreon list' : 'Afdian list'
try {
  const rows = patreon
    ? await fetchPatreon(SPONSORKIT_PATREON_TOKEN)
    : await fetchList(SPONSORKIT_AFDIAN_USER_ID, SPONSORKIT_AFDIAN_TOKEN)
  stage = 'SVG rendering'
  const svg = await render(rows, patreon ? PATREON_HIDDEN_IDS : AFDIAN_HIDDEN_IDS, fetch, patreon ? 'patreon' : 'afdian')
  stage = 'SVG write'
  await writeFile(patreon ? 'patreon.svg' : 'sponsors.svg', svg)
} catch (error) {
  const reason = error instanceof SponsorError ? error.message : stage + ' failed'
  console.error('Sponsor sync failed.', reason)
  process.exitCode = 1
}
