'use client';

import { useEffect, useState } from 'react';
import { userApi } from '@/lib/api';
import { useChatStore } from '@/store/chatStore';
import type { UserPreferences } from '@/types';

export default function SettingsPage() {
  const [prefs, setPrefs] = useState<UserPreferences>({
    displayName: '',
    defaultModel: 'us.amazon.nova-micro-v1:0',
    useKnowledgeBase: true,
    maxHistoryMessages: 20,
    emailNotifications: true,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const setUseKnowledgeBase = useChatStore((state) => state.setUseKnowledgeBase);

  useEffect(() => {
    userApi
      .getPreferences()
      .then((loaded) => {
        setPrefs(loaded);
        if (typeof loaded.useKnowledgeBase === 'boolean') {
          setUseKnowledgeBase(loaded.useKnowledgeBase);
        }
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [setUseKnowledgeBase]);

  const handleSave = async () => {
    setSaving(true);
    setSaved(false);
    try {
      await userApi.updatePreferences(prefs);
      setUseKnowledgeBase(prefs.useKnowledgeBase);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      console.error('Failed to save preferences:', err);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600" />
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-2xl">
        <h1 className="text-2xl font-bold text-gray-900 mb-6">Settings</h1>

        <div className="space-y-6 rounded-xl bg-white border border-gray-200 p-6 shadow-sm">
          {/* Display Name */}
          <div>
            <label className="block text-sm font-medium text-gray-700">Display Name</label>
            <input
              type="text"
              value={prefs.displayName}
              onChange={(e) => setPrefs({ ...prefs, displayName: e.target.value })}
              className="mt-1 w-full rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>

          {/* Default Model */}
          <div>
            <label className="block text-sm font-medium text-gray-700">Default Model</label>
            <select
              value={prefs.defaultModel}
              onChange={(e) => setPrefs({ ...prefs, defaultModel: e.target.value })}
              className="mt-1 w-full rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-200"
            >
              <option value="us.amazon.nova-micro-v1:0">Amazon Nova Micro (cheapest)</option>
              <option value="us.amazon.nova-lite-v1:0">Amazon Nova Lite (multimodal)</option>
            </select>
          </div>

          {/* Max History Messages */}
          <div>
            <label className="block text-sm font-medium text-gray-700">
              Max conversation history (messages)
            </label>
            <input
              type="number"
              min={5}
              max={50}
              value={prefs.maxHistoryMessages}
              onChange={(e) => setPrefs({ ...prefs, maxHistoryMessages: parseInt(e.target.value) || 20 })}
              className="mt-1 w-32 rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>

          {/* Toggles */}
          <div className="space-y-3">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.useKnowledgeBase}
                onChange={(e) => setPrefs({ ...prefs, useKnowledgeBase: e.target.checked })}
                className="h-4 w-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span className="text-sm text-gray-700">Enable knowledge base search by default</span>
            </label>

            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={prefs.emailNotifications}
                onChange={(e) => setPrefs({ ...prefs, emailNotifications: e.target.checked })}
                className="h-4 w-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span className="text-sm text-gray-700">Email notifications for task reminders</span>
            </label>
          </div>

          {/* Save */}
          <div className="flex items-center gap-3">
            <button
              onClick={handleSave}
              disabled={saving}
              className="rounded-lg bg-primary-600 px-6 py-2 text-sm font-medium text-white hover:bg-primary-700 disabled:opacity-50 transition-colors"
            >
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
            {saved && <span className="text-sm text-green-600">Saved!</span>}
          </div>
        </div>
      </div>
    </div>
  );
}
