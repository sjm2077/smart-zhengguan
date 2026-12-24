import { pathToFileURL } from 'node:url'
import { join } from 'node:path'
import { createInterface } from 'node:readline'

const home = process.cwd()
const entry = join(home, 'node_modules/node-llama-cpp/dist/index.js')
const { getLlama, LlamaChatSession, LlamaLogLevel } = await import(pathToFileURL(entry).href)

const cuda = process.env.ZHENGGUAN_CUDA === '1'
const llama = await getLlama({
  gpu: cuda ? 'cuda' : false, build: 'never', skipDownload: true, progressLogs: false,
  maxThreads: 4, logLevel: LlamaLogLevel.disabled,
})
const lines = createInterface({ input: process.stdin, crlfDelay: Infinity })
let model
async function answerOne(input) {
  const warm = !!model
  model ??= await llama.loadModel({
    modelPath: join(home, input.large ? 'qwen4.gguf' : 'qwen.gguf'),
    gpuLayers: cuda ? 'auto' : 0
  })
  const context = await model.createContext({ contextSize: 2048, threads: 4 })
  try {
    const session = new LlamaChatSession({
      contextSequence: context.getSequence(),
      systemPrompt: '你是校内研究生培养助手。只根据给定事实，用简体中文给出一条具体、可执行的核对或沟通建议，不超过六十字。不复述数字，不添加个人信息，不推断原因、诊断、处分或政策。指出可核对的记录和字段，不假定负责人或时限。只写建议正文。'
    })
    const answer = await session.prompt('事实：' + input.facts + '\n关注点：' + input.question + (input.large ? ' /no_think' : ''), {
      temperature: 0, maxTokens: 112,
    })
    return { answer: answer.trim(), device: model.gpuLayers > 0 ? llama.gpu || 'cpu' : 'cpu',
      gpuLayers: model.gpuLayers, warm }
  } finally {
    await context.dispose()
  }
}

try {
  for await (const line of lines) {
    const result = await answerOne(JSON.parse(line))
    process.stdout.write(JSON.stringify(result) + '\n')
  }
} finally {
  await model?.dispose()
  await llama.dispose()
}

