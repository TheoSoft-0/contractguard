import type {} from './index.d'
import { contextBridge, ipcRenderer } from 'electron'
import { electronAPI } from '@electron-toolkit/preload'

const api: ContractGuardAPI = {
  getBackendHealth: () => ipcRenderer.invoke('backend:get-health'),
  getModelHealth: () => ipcRenderer.invoke('ollama:get-model-health'),
  getContracts: () => ipcRenderer.invoke('backend:get-contracts'),
  getQualityReports: () => ipcRenderer.invoke('backend:get-quality-reports'),
  getPaidOrderSummary: () => ipcRenderer.invoke('backend:get-paid-order-summary'),
  chatWithAgent: (question) => ipcRenderer.invoke('backend:agent-chat', question)
}

if (process.contextIsolated) {
  try {
    contextBridge.exposeInMainWorld('electron', electronAPI)
    contextBridge.exposeInMainWorld('api', api)
  } catch (error) {
    console.error(error)
  }
} else {
  window.electron = electronAPI
  window.api = api
}
