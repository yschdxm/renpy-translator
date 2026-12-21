// 全量源文件参与分母。阻止 ?raw 等导入把未测页面伪装成 0/0 的 100%。
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'

const summary = JSON.parse(readFileSync('coverage/coverage-summary.json', 'utf8'))
const pages = readdirSync('src/pages').filter(file => file.endsWith('.vue'))
const invalid = pages.filter(file => !summary[resolve('src/pages', file)]?.lines.total)
if (!pages.length || invalid.length) throw Error('页面覆盖率分母缺失 ' + invalid.join(', '))
const tested = pages.filter(file => summary[resolve('src/pages', file)].lines.covered > 0)
console.log('Vitest 执行过代码的页面文件', tested.length, '/', pages.length)
