/**
 * BLE Manager — oleap-ble-sdk 的 Vue 响应式封装
 *
 * 提供：
 *  - 全局响应式连接状态（任何页面都能 watch）
 *  - 初始化、扫描、连接、录音、Flash 下载
 *  - 自动重连上次设备
 *  - 事件订阅管理（防泄漏）
 */

import { reactive, readonly } from 'vue'

// #ifdef APP
import OleapBleSdk from '@/uni_modules/oleap-ble-sdk/index.js'
// #endif

/* ----------------------------- Types ----------------------------- */

export interface BleDevice {
  deviceId: string
  name: string
  rssi?: number
  manufacturerDataHex?: string
  source?: 'scan' | 'bonded' | 'remembered'
}

export interface RecordingProgress {
  sessionId?: string
  durationMs: number
  frameCount: number
  lostFrames: number
  outOfOrderFrames?: number
  badFrames?: number
  sampleRate?: number
  channels?: number
}

export interface RecordingResult {
  filePath: string
  format: string
  durationMs: number
  size: number
}

export interface FlashFile {
  fileId: number
  fileLength: number
  sampleRate?: number
  channels?: number
  recordTime?: number
}

export type BleScene = 'personal' | 'call' | 'media' | 'ambient'
export type AudioFormat = 'wav' | 'mp3'

/* ----------------------------- State ----------------------------- */

interface BleState {
  initialized: boolean
  bluetoothEnabled: boolean
  permissionGranted: boolean
  scanning: boolean
  connected: boolean
  device: BleDevice | null
  battery: number | null
  sn: string
  firmware: string
  hardware: string
  channelsReady: boolean
  recording: boolean
  progress: RecordingProgress | null
  decodePhase: string
  decodeProgress: number
  discoveredDevices: BleDevice[]
  lastError: string
}

const state = reactive<BleState>({
  initialized: false,
  bluetoothEnabled: false,
  permissionGranted: false,
  scanning: false,
  connected: false,
  device: null,
  battery: null,
  sn: '',
  firmware: '',
  hardware: '',
  channelsReady: false,
  recording: false,
  progress: null,
  decodePhase: '',
  decodeProgress: 0,
  discoveredDevices: [],
  lastError: ''
})

const STORAGE_KEY_DEVICE = 'em_ble_last_device'
const STORAGE_KEY_AUTO = 'em_ble_auto_connect'

/* ----------------------------- Disposers ----------------------------- */

let disposers: Array<() => void> = []
let deviceFoundHandlers: Array<(device: BleDevice) => void> = []

function dispose() {
  disposers.forEach((d) => { try { d() } catch {} })
  disposers = []
  deviceFoundHandlers = []
}

function notifyDeviceFound(device: BleDevice) {
  deviceFoundHandlers.forEach((handler) => {
    try { handler(device) } catch {}
  })
}

/* ----------------------------- SDK Loader ----------------------------- */

/**
 * 加载 BLE SDK 实例。
 * #ifdef APP：使用静态 import，再取 .default / .OleapBle
 * #ifndef APP：返回 null（H5 / 小程序不支持）
 */
function loadSdk(): any {
  // #ifdef APP
  const sdk = OleapBleSdk?.OleapBle || OleapBleSdk?.default || OleapBleSdk
  if (sdk && typeof sdk.init === 'function') {
    return sdk
  }
  // #endif
  return null
}

/* ----------------------------- Public API ----------------------------- */

export const bleManager = {
  /** 响应式只读状态 */
  state: readonly(state) as BleState,

  /** 平台是否支持 BLE（H5 不支持） */
  get isSupported(): boolean {
    // #ifdef APP-PLUS
    return true
    // #endif
    // #ifndef APP-PLUS
    return false
    // #endif
  },

  /** 初始化 SDK + 注册全局事件 */
  async init(): Promise<void> {
    if (state.initialized) return
    const sdk = loadSdk()
    if (!sdk) {
      state.lastError = '当前平台不支持 BLE（需 App 真机运行）'
      console.warn('[BLE] SDK 不可用，跳过初始化')
      return
    }

    try {
      console.log('[BLE] 正在初始化...')
      await sdk.init({ logLevel: 'warn' })
      state.initialized = true
      console.log('[BLE] 初始化成功')

      const bt = await sdk.getBluetoothState()
      state.bluetoothEnabled = bt?.enabled ?? false
      state.permissionGranted = bt?.permissionGranted ?? false

      // 全局事件订阅
      disposers.push(
        sdk.onDeviceFound((d: any) => {
          if (!d?.deviceId) return
          const exists = state.discoveredDevices.find((x) => x.deviceId === d.deviceId)
          const device: BleDevice = {
            deviceId: d.deviceId,
            name: d.name || '未知设备',
            rssi: d.rssi,
            manufacturerDataHex: d.manufacturerDataHex,
            source: 'scan'
          }
          if (exists) {
            Object.assign(exists, device)
          } else {
            state.discoveredDevices.push(device)
          }
          notifyDeviceFound(device)
        }),
        sdk.onConnectionChanged((e: any) => {
          state.connected = e?.connected ?? false
          if (e?.connected && e?.device) {
            state.device = {
              deviceId: e.device.deviceId,
              name: e.device.name || '未知设备',
              rssi: e.device.rssi
            }
            state.channelsReady = !!(e.channels?.recordReady && e.channels?.notificationsReady)
            // 持久化
            uni.setStorageSync(STORAGE_KEY_DEVICE, JSON.stringify(state.device))
          } else {
            state.channelsReady = false
          }
        }),
        sdk.onRecordingProgress((e: any) => {
          if (e?.flash) return
          state.progress = {
            sessionId: e?.sessionId,
            durationMs: e?.durationMs ?? 0,
            frameCount: e?.frameCount ?? 0,
            lostFrames: e?.lostFrames ?? 0,
            outOfOrderFrames: e?.outOfOrderFrames ?? 0,
            badFrames: e?.badFrames ?? 0,
            sampleRate: e?.sampleRate,
            channels: e?.channels
          }
        }),
        sdk.onDecodeProgress((e: any) => {
          state.decodePhase = e?.phase || ''
          state.decodeProgress = e?.progress ?? 0
        }),
        sdk.onError((e: any) => {
          state.lastError = e?.message || '未知 BLE 错误'
        })
      )

      // 尝试自动重连
      if (uni.getStorageSync(STORAGE_KEY_AUTO) !== false) {
        this.tryAutoConnect()
      }
    } catch (e: any) {
      console.error('[BLE] 初始化失败:', e?.message)
      state.lastError = e?.message || 'BLE 初始化失败'
    }
  },

  async requestPermissions(): Promise<boolean> {
    const sdk = loadSdk()
    if (!sdk) return false
    try {
      const r = await sdk.requestPermissions()
      state.permissionGranted = r?.granted ?? false
      state.bluetoothEnabled = r?.bluetoothEnabled ?? state.bluetoothEnabled
      return state.permissionGranted
    } catch {
      return false
    }
  },

  async scan(timeoutMs = 5000): Promise<void> {
    const sdk = loadSdk()
    if (!sdk || !state.initialized) {
      uni.showToast({ icon: 'none', title: 'BLE 未初始化，请重启 App' })
      return
    }
    state.scanning = true
    state.discoveredDevices = []
    state.lastError = ''
    try {
      console.log('[BLE] 开始扫描...')
      await sdk.startScan({ timeoutMs })
      console.log('[BLE] 扫描完成, 发现设备:', state.discoveredDevices.length)
    } catch (e: any) {
      console.error('[BLE] 扫描失败:', e?.message)
      state.lastError = e?.message || '扫描失败'
    } finally {
      state.scanning = false
    }
  },

  async stopScan(): Promise<void> {
    const sdk = loadSdk()
    if (!sdk) return
    try { await sdk.stopScan() } catch {}
    state.scanning = false
  },

  onDeviceFound(callback: (device: BleDevice) => void): () => void {
    deviceFoundHandlers.push(callback)
    state.discoveredDevices.forEach((device) => callback(device))
    return () => {
      deviceFoundHandlers = deviceFoundHandlers.filter((handler) => handler !== callback)
    }
  },

  async startDiscovery(timeoutMs = 5000): Promise<void> {
    return this.scan(timeoutMs)
  },

  async stopDiscovery(): Promise<void> {
    return this.stopScan()
  },

  async connect(device: BleDevice | string): Promise<void> {
    const sdk = loadSdk()
    if (!sdk) throw new Error('BLE 不可用')

    const bt = await sdk.getBluetoothState()
    if (!bt?.enabled) {
      throw new Error('系统蓝牙未开启')
    }

    const target = typeof device === 'string'
      ? state.discoveredDevices.find((d) => d.deviceId === device) || { deviceId: device, name: '未知设备' }
      : device
    state.lastError = ''
    console.log('[BLE] 正在连接:', target.name || target.deviceId)
    await sdk.connect({ deviceId: target.deviceId, name: target.name })
  },

  async disconnect(): Promise<void> {
    const sdk = loadSdk()
    if (!sdk) return
    await sdk.disconnect()
    state.connected = false
    state.device = null
    state.battery = null
    state.channelsReady = false
  },

  async getBattery(): Promise<number> {
    const sdk = loadSdk()
    if (!sdk || !state.connected) return -1
    const b = await sdk.getBattery()
    const val = typeof b === 'number' ? b : b?.battery ?? -1
    state.battery = val
    return val
  },

  async getDeviceInfo(): Promise<void> {
    const sdk = loadSdk()
    if (!sdk || !state.connected) return
    try {
      const [sn, fw, hw, bat] = await Promise.allSettled([
        sdk.getSn(),
        sdk.getFirmwareVersion(),
        sdk.getHardwareVersion(),
        sdk.getBattery()
      ])
      state.sn = (sn as any).value?.sn || (sn as any).value || ''
      state.firmware = (fw as any).value?.version || (fw as any).value || ''
      state.hardware = (hw as any).value?.version || (hw as any).value || ''
      const batVal = (bat as any).value
      state.battery = typeof batVal === 'number' ? batVal : batVal?.battery ?? null
    } catch {}
  },

  async startRecording(scene: BleScene = 'personal'): Promise<void> {
    const sdk = loadSdk()
    if (!sdk || !state.connected) throw new Error('设备未连接')
    state.recording = true
    state.progress = null
    state.decodePhase = ''
    state.decodeProgress = 0
    await sdk.startRecording({ scene })
  },

  async stopRecording(format: AudioFormat = 'wav'): Promise<RecordingResult> {
    const sdk = loadSdk()
    if (!sdk) throw new Error('BLE 不可用')
    const result = await sdk.stopRecording({ format })
    state.recording = false
    return {
      filePath: result?.filePath || '',
      format: result?.format || format,
      durationMs: result?.durationMs ?? 0,
      size: result?.size ?? 0
    }
  },

  async listFlash(): Promise<FlashFile[]> {
    const sdk = loadSdk()
    if (!sdk || !state.connected) return []
    return await sdk.listFlashRecordings() || []
  },

  async downloadFlash(opts: {
    fileId: number
    format?: AudioFormat
    deleteAfterSuccess?: boolean
  }): Promise<RecordingResult> {
    const sdk = loadSdk()
    if (!sdk) throw new Error('BLE 不可用')
    const r = await sdk.downloadFlashRecording({
      fileId: opts.fileId,
      format: opts.format || 'wav',
      deleteAfterSuccess: opts.deleteAfterSuccess ?? false
    })
    return { filePath: r?.filePath || '', format: r?.format || 'wav', durationMs: r?.durationMs ?? 0, size: r?.size ?? 0 }
  },

  async stopFlashDownload(): Promise<void> {
    const sdk = loadSdk()
    if (!sdk) return
    await sdk.stopFlashDownload()
  },

  /** 尝试连接上次使用的设备 */
  async tryAutoConnect(): Promise<void> {
    try {
      const raw = uni.getStorageSync(STORAGE_KEY_DEVICE)
      if (!raw) return
      const dev: BleDevice = JSON.parse(raw)
      if (!dev?.deviceId) return

      const sdk = loadSdk()
      if (!sdk) return

      const bt = await sdk.getBluetoothState()
      if (!bt?.enabled) {
        console.log('[BLE] 蓝牙未开启，跳过自动重连')
        return
      }

      console.log('[BLE] 尝试自动重连:', dev.name)
      await this.connect(dev)
    } catch (e: any) {
      console.warn('[BLE] 自动重连失败:', e?.message || e)
    }
  },

  setAutoConnect(v: boolean): void {
    uni.setStorageSync(STORAGE_KEY_AUTO, v)
  },

  getAutoConnect(): boolean {
    return uni.getStorageSync(STORAGE_KEY_AUTO) !== false
  },

  destroy(): void {
    dispose()
    state.initialized = false
  }
}
