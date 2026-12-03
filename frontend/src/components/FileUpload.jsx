/** @component FileUpload — Drag-and-drop CSV and Excel dataset uploader. */
import React, { useRef, useState } from "react";
import { FileSpreadsheet, UploadCloud } from "lucide-react";

export default function FileUpload({ onFileSelect, accept = ".csv,.xlsx,.xls", selectedFile }) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) onFileSelect(file);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={handleDrop}
      onClick={() => inputRef.current?.click()}
      className={`border-2 border-dashed rounded p-6 text-center cursor-pointer transition-colors ${
        dragOver
          ? "border-[#0284C7] bg-blue-50"
          : "border-slate-300 bg-slate-50 hover:border-[#0F3A68] hover:bg-slate-100/70"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFileSelect(f);
        }}
      />
      <div className="flex flex-col items-center gap-2">
        <div className="p-2.5 rounded-full bg-white border border-slate-300 text-[#0F3A68]">
          {selectedFile ? <FileSpreadsheet className="w-6 h-6 text-teal-700" /> : <UploadCloud className="w-6 h-6" />}
        </div>
        {selectedFile ? (
          <>
            <div className="text-sm font-semibold text-[#0B2D52]">{selectedFile.name}</div>
            <div className="text-xs text-slate-500">
              {(selectedFile.size / 1024).toFixed(1)} KB — Click or drop another file to replace
            </div>
          </>
        ) : (
          <>
            <div className="text-sm font-semibold text-[#0B2D52]">
              Drop CSV or Excel (.xlsx) Electricity Dataset Here
            </div>
            <div className="text-xs text-slate-500">
              Supports Consumer ID, Meter ID, Date, Time, Area, Category, Consumption (kWh), Tariff, Weather
            </div>
          </>
        )}
      </div>
    </div>
  );
}
