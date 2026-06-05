/**
 * 统一 HTTP 请求封装
 *
 * Base URL 解析（按优先级）：
 *  1. 用户在「设置」里手动填写的 em_api_base（真机连电脑必填）
 *  2. 默认 '/api'（H5 dev/prod 同源代理；APP 端 fallback 到 8000）
 */

declare const process: any

export function resolveApiBase(): string {
  // H5 开发模式强制走同源代理（不受用户设置影响）
  // #ifdef H5
  return '/api'
  // #endif

  // App / 其他端：优先使用用户设置，否则 fallback
  // #ifndef H5
  const userBase = uni.getStorageSync('em_api_base')
  if (userBase) return stripTrailingSlash(userBase)
  return 'http://localhost:8000/api'
  // #endif
}

function stripTrailingSlash(s: string): string {
  return s.replace(/\/+$/, '')
}

export type Method = 'GET' | 'POST' | 'PUT' | 'DELETE'

export interface RequestOptions {
  url: string
  method?: Method
  data?: any
  header?: Record<string, string>
  timeout?: number
  /** 最大重试次数（仅 GET 请求和网络错误时重试），默认 0 */
  retries?: number
}

/** 判断是否为网络瞬时错误，值得重试 */
function isRetryableError(err: any): boolean {
  const msg = (err?.message || err?.errMsg || '') as string
  return /timeout|network|超时|网络|ECONNREFUSED|ETIMEDOUT|ENOTFOUND/i.test(msg)
}

export async function request<T = any>(opts: RequestOptions): Promise<T> {
  const { url, method = 'GET', data, header, timeout = 60000, retries = 0 } = opts
  const maxRetries = Math.min(retries, 3)  // 最多重试 3 次

  let lastError: any

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      const result = await doRequest<T>({ url, method, data, header, timeout })
      return result
    } catch (err: any) {
      lastError = err
      // 仅 GET 请求且网络错误才重试
      if (attempt < maxRetries && method === 'GET' && isRetryableError(err)) {
        const delay = Math.min(1000 * Math.pow(2, attempt), 8000)  // 指数退避，上限 8s
        console.warn(`[HTTP] 请求失败，${delay}ms 后重试 (${attempt + 1}/${maxRetries}): ${url}`)
        await new Promise(r => setTimeout(r, delay))
        continue
      }
      break
    }
  }

  throw lastError
}

async function doRequest<T = any>(opts: RequestOptions): Promise<T> {
  const { url, method = 'GET', data, header, timeout = 60000 } = opts
  return new Promise<T>((resolve, reject) => {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(header || {}),
    }
    const apiKey = uni.getStorageSync('em_api_key')
    if (apiKey) {
      headers['X-API-Key'] = apiKey
    }

    uni.request({
      url: resolveApiBase() + url,
      method,
      data,
      timeout,
      header: headers,
      success: (res: any) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          const body = res.data
          if (body && body.ok === false) reject(new Error(body.error || '请求失败'))
          else resolve((body && body.data !== undefined ? body.data : body) as T)
        } else {
          reject(new Error(`HTTP ${res.statusCode}: ${res.errMsg || ''}`))
        }
      },
      fail: (err) => reject(new Error(err.errMsg || '网络错误，请检查后端地址'))
    })
  })
}
