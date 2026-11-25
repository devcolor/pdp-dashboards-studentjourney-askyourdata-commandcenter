"use client";

import { useCallback, useState } from "react";

import { useApiResource } from "@/hooks/use-api-resource";
import { describeError } from "@/lib/errors";
import { type AiSettingsChanges, fetchAiSettings, updateAiSettings } from "@/services/command-center";

/**
 * Command Center › AI Settings: the college's AI as the server has it, and `change` to save a change to it. A
 * refused change keeps what was saved and says why. `refresh` loads it again quietly, after a person's Askme
 * with AI changes the counts.
 */
export function useAiSettings() {
  const { resource, retry, refresh, setData } = useApiResource(fetchAiSettings);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const change = useCallback(
    async (changes: AiSettingsChanges) => {
      setSaving(true);
      setError(null);
      try {
        setData(await updateAiSettings(changes));
      } catch (caught) {
        setError(describeError(caught, "The change couldn't be saved."));
      } finally {
        setSaving(false);
      }
    },
    [setData],
  );

  return { resource, retry, refresh, change, saving, error };
}
