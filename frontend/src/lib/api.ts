import { getIdToken } from './auth';
import { API_BASE_URL } from './constants';
import type { Conversation, Task, Document, UserPreferences } from '@/types';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = await getIdToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: 'Request failed' }));
    throw new Error(error.error || `HTTP ${response.status}`);
  }

  if (response.status === 204) return {} as T;
  return response.json();
}

// Conversations
export const conversationsApi = {
  list: () => request<Conversation[]>('/conversations'),
  get: (id: string) =>
    request<{ conversation: Conversation; messages: any[] }>(`/conversations/${id}`),
  delete: (id: string) => request(`/conversations/${id}`, { method: 'DELETE' }),
};

// Tasks
export const tasksApi = {
  list: (status?: string) =>
    request<Task[]>(`/tasks${status ? `?status=${status}` : ''}`),
  get: (id: string) => request<Task>(`/tasks/${id}`),
  create: (data: Partial<Task>) =>
    request<Task>('/tasks', { method: 'POST', body: JSON.stringify(data) }),
  update: (id: string, data: Partial<Task>) =>
    request<Task>(`/tasks/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  delete: (id: string) => request(`/tasks/${id}`, { method: 'DELETE' }),
};

// Documents
export const documentsApi = {
  list: () => request<Document[]>('/documents'),
  getUploadUrl: (filename: string, contentType: string) =>
    request<{ documentId: string; uploadUrl: string; s3Key: string }>(
      '/documents/presigned-url',
      { method: 'POST', body: JSON.stringify({ filename, contentType }) }
    ),
  delete: (s3Key: string) =>
    request('/documents', { method: 'DELETE', body: JSON.stringify({ s3Key }) }),
  deleteById: (documentId: string) =>
    request('/documents', { method: 'DELETE', body: JSON.stringify({ documentId }) }),
  upload: async (file: File) => {
    const { uploadUrl } = await documentsApi.getUploadUrl(file.name, file.type);
    await fetch(uploadUrl, {
      method: 'PUT',
      body: file,
      headers: { 'Content-Type': file.type },
    });
  },
};

// User Preferences
export const userApi = {
  getPreferences: () => request<UserPreferences>('/users/preferences'),
  updatePreferences: (data: Partial<UserPreferences>) =>
    request<UserPreferences>('/users/preferences', {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
};
