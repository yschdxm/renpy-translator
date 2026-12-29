// 只有固定文案与校验过的状态码可进入公开日志。不要传入原始异常或响应正文。
export class SponsorError extends Error {}

export async function fetchResponse(source, request, url, options) {
  let response
  try {
    response = await request(url, options)
  } catch (error) {
    if (error?.name === 'TimeoutError') throw new SponsorError(source + ' request timed out')
    const code = error?.cause?.code
    const known = ['ECONNRESET', 'ENOTFOUND', 'EAI_AGAIN', 'ECONNREFUSED', 'UND_ERR_CONNECT_TIMEOUT']
    throw new SponsorError(source + ' request failed' + (known.includes(code) ? ' ' + code : ''))
  }
  if (!response.ok) throw new SponsorError(source + ' HTTP ' + response.status)
  return response
}

export async function readJson(source, response) {
  try {
    return await response.json()
  } catch (error) {
    throw new SponsorError(source + (error instanceof SyntaxError ? ' invalid JSON' : ' response read failed'))
  }
}
