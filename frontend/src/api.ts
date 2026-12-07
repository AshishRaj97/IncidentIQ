import type { DashboardData, Job } from './types'
const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
async function request<T>(path:string, init?:RequestInit):Promise<T>{
  const response = await fetch(`${API}${path}`, init)
  if(!response.ok){
    let message = `Request failed (${response.status})`
    try { const body = await response.json(); message = body.detail || body.message || body.error || message } catch {}
    throw new Error(message)
  }
  return response.json()
}
export async function uploadFile(file:File){
  const body = new FormData(); body.append('file',file)
  return request<{job_id:string;status:string;filename:string}>('/api/v1/uploads',{method:'POST',body})
}
export const getJob=(id:string)=>request<Job>(`/api/v1/uploads/${id}`)
export const getDashboard=(id:string)=>request<DashboardData>(`/api/v1/datasets/${id}/dashboard`)
export const getReport=(id:string)=>request<{status:string;report:string|null;error?:string}>(`/api/v1/datasets/${id}/report`)
export const getDataset=(id:string)=>request<any>(`/api/v1/datasets/${id}`)
export const API_BASE=API
