import { useCallback } from "react";
import { useNotice } from "../../../../../shared/ui/NoticeContext";
import type { FieldOutDTO, LonLat } from "../../../fields";

export function useFieldBorderEditor({
  setFieldBorder, setSelectedFieldId, fieldName, selectedFieldId, fieldBorder,
  createFieldRecord, updateFieldRecord, refreshFields, addError, onSaveSuccess, onUpdateSuccess,
}: {
  setFieldBorder: (border: LonLat[] | null) => void;
  setSelectedFieldId: (id: number | null) => void;
  fieldName: string;
  selectedFieldId: number | null;
  fieldBorder: LonLat[] | null;
  createFieldRecord: (payload: { name: string; coordinates: LonLat[]; metadata: Record<string, unknown> }) => Promise<FieldOutDTO>;
  updateFieldRecord: (payload: { fieldId: number; name: string; coordinates: LonLat[] }) => Promise<FieldOutDTO>;
  refreshFields: () => void;
  addError: (message: string) => void;
  onSaveSuccess?: (field: FieldOutDTO) => void;
  onUpdateSuccess?: (field: FieldOutDTO) => void;
}) {
  const { notify } = useNotice();
  const clearFieldBorder = useCallback(() => {
    setFieldBorder(null);
    setSelectedFieldId(null);
  }, [setFieldBorder, setSelectedFieldId]);

  const saveFieldBorder = useCallback(async () => {
    if (!fieldBorder || fieldBorder.length < 3) { addError("Draw a field polygon (min 3 points) before saving."); return; }
    if (!fieldName.trim()) { addError("Please enter a field name."); return; }
    try {
      const data = await createFieldRecord({ name: fieldName.trim(), coordinates: fieldBorder, metadata: {} });
      onSaveSuccess?.(data);
      if (!onSaveSuccess) notify(`Saved field "${data.name}" (id=${data.id})`, "success");
      refreshFields();
      setSelectedFieldId(data.id);
      return data;
    } catch (error) { addError(error instanceof Error ? error.message : "Failed to save field"); }
  }, [addError, createFieldRecord, fieldBorder, fieldName, notify, onSaveSuccess, refreshFields, setSelectedFieldId]);

  const updateFieldBorder = useCallback(async () => {
    if (selectedFieldId == null) { addError("Select a field to update."); return; }
    if (!fieldBorder || fieldBorder.length < 3) { addError("Draw a field polygon (min 3 points) before updating."); return; }
    if (!fieldName.trim()) { addError("Please enter a field name."); return; }
    try {
      const data = await updateFieldRecord({ fieldId: selectedFieldId, name: fieldName.trim(), coordinates: fieldBorder });
      onUpdateSuccess?.(data);
      if (!onUpdateSuccess) notify(`Updated field "${data.name}" (id=${data.id})`, "success");
      refreshFields();
      return data;
    } catch (error) { addError(error instanceof Error ? error.message : "Failed to update field"); }
  }, [addError, fieldBorder, fieldName, notify, onUpdateSuccess, refreshFields, selectedFieldId, updateFieldRecord]);

  return { clearFieldBorder, saveFieldBorder, updateFieldBorder };
}
